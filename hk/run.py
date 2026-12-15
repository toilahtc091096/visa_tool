"""POST /run-hk: case JSON + files -> ImmD saved application (refNo). docs/hk_spec.md sections 6.2 and 9.

dry_run (default): fetch the files, check them, build the form body and return it. Nothing is sent to ImmD.
Real run: needs a session that passed the captcha on /web/hk; uploads the files, drawFormA,
signingFormA, saveCase, then closes the session (releases the ticket) and saves a row in
hk_applications (status saved with the refNo, or error with the failed step).

Both: unless the case already has a file of kind "lich_trinh", the itinerary PDF is made from
hk/templates/itinerary.docx (hk/itinerary.py), added as OTHER "lich_trinh.pdf" and a copy is
written to resources/hongkong/output/<passport>/ for staff to check.
"""
from __future__ import annotations

import base64
import copy
from dataclasses import dataclass
from pathlib import Path

from database.crud import hk_application
from database.house import current_house
from hk import images, itinerary, preview
from hk.form_builder import FormError, build_draw_body, full_name, warnings_for
from hk.immd_client import ImmdError
from hk.models import DEPOSIT_KINDS, INCOME_KINDS, LEAVE_KINDS, VISIT_KINDS, CaseFile, HkCase, RunHkRequest
from hk.session import HkSessionError, HkSessionStore
from utils.app_logging import log_event

ROOT = Path(__file__).resolve().parent.parent
LOCAL_ROOT = ROOT / "resources" / "hongkong"       # local_folder must be inside (tests / mock case)
OUTPUT_ROOT = LOCAL_ROOT / "output"                  # generated itinerary copies (gitignored)
MAX_FILE_BYTES = 5 * 1024 * 1024
ALLOWED_EXT = {"jpg", "jpeg", "png", "pdf", "gif", "tif", "tiff"}

# ImmD upload slot per type: (id of the box on the page, max files). From the HAR; order = order on the form.
SLOTS = {
    "TRAVEL_DOC": (3, 5),
    "INCOME_DOC_PROOF": (13, 5),
    "DEPOSIT_DOC_PROOF": (13, 5),
    "VISIT_DOC_PROOF_1": (13, 5),
    "VISIT_DOC_PROOF_2": (13, 5),
    "VISIT_DOC_PROOF_3": (13, 5),
    "TRANSPORT_ARRANGE": (4, 5),
    "OTHER": (11, 5),
    "PHOTO": (1, 1),
}
REQUIRED_KINDS = {"passport": "hộ chiếu", "photo": "ảnh thẻ", "ve": "vé máy bay", "dat_phong": "xác nhận đặt phòng"}
# Ticket + hotel + itinerary go to ImmD as ONE PDF in the ticket's slot (TRANSPORT_ARRANGE), in this order,
# so they take no room in OTHER (5 files at most). Name = the ticket's name.
TRAVEL_MERGE = ("ve", "dat_phong", "lich_trinh")


class RunHkError(Exception):
    def __init__(self, message: str, status: int = 400, errors: list[str] | None = None, step: str = ""):
        super().__init__(message)
        self.message = message
        self.status = status
        self.errors = errors or [message]
        self.step = step


@dataclass
class Upload:
    name: str           # name sent to ImmD
    kind: str
    file_type: str
    data: bytes


def file_type_of(kind: str, visit_index: int = 1) -> str:
    if kind == "passport":
        return "TRAVEL_DOC"
    if kind == "photo":
        return "PHOTO"
    if kind == "ve":
        return "TRANSPORT_ARRANGE"
    if kind in INCOME_KINDS or kind in LEAVE_KINDS:
        return "INCOME_DOC_PROOF"
    if kind in DEPOSIT_KINDS:
        return "DEPOSIT_DOC_PROOF"
    if kind in VISIT_KINDS:
        return f"VISIT_DOC_PROOF_{visit_index}"
    return "OTHER"


# ---- files ----

def fetch_files(req: RunHkRequest) -> dict[str, bytes]:
    names = [f.name for f in req.case.files] + [req.case.signature.name]
    if req.local_folder:
        folder = (ROOT / req.local_folder).resolve()
        if LOCAL_ROOT.resolve() not in folder.parents and folder != LOCAL_ROOT.resolve():
            raise RunHkError("local_folder phải nằm trong resources/hongkong/")
        out = {}
        for n in names:
            p = folder / n
            if not p.is_file():
                raise RunHkError(f"Không thấy file {n} trong {req.local_folder}")
            out[n] = p.read_bytes()
        return out
    return _fetch_r2(req.r2_folder.strip("/"), names)


def _fetch_r2(folder: str, names: list[str]) -> dict[str, bytes]:
    from utils.r2_env import build_r2_client
    s3, config = build_r2_client(log=False)
    out = {}
    for n in names:
        key = f"{folder}/{n}"
        try:
            out[n] = s3.get_object(Bucket=config.bucket_name, Key=key)["Body"].read()
        except Exception as exc:
            raise RunHkError(f"Không tải được r2://{config.bucket_name}/{key} ({exc.__class__.__name__})", 400) from exc
    return out


def plan_uploads(case: HkCase, blobs: dict[str, bytes]) -> list[Upload]:
    """Files in form order, photo as JPEG 1200x1600. Raises RunHkError with every problem found."""
    errors = []
    kinds = {f.kind for f in case.files}
    for kind, label in REQUIRED_KINDS.items():
        if kind not in kinds:
            errors.append(f"Thiếu {label} ({kind})")
    if not kinds & INCOME_KINDS:
        errors.append("Thiếu giấy chứng minh công việc")
    if not kinds & DEPOSIT_KINDS:
        errors.append("Thiếu giấy chứng minh tài chính (sổ tiết kiệm / xác nhận số dư)")
    if sum(1 for f in case.files if f.kind == "photo") > 1:
        errors.append("Chỉ được 1 ảnh thẻ")

    uploads: list[Upload] = []
    for f in case.files:
        data = blobs[f.name]
        ext = f.name.rsplit(".", 1)[-1].lower() if "." in f.name else ""
        name = f.name
        if f.kind == "photo":
            try:
                data, name = images.photo_jpeg(data), f.name.rsplit(".", 1)[0] + ".jpg"
            except ValueError as exc:
                errors.append(f"Ảnh thẻ {f.name}: {exc}")
                continue
        elif ext not in ALLOWED_EXT:
            errors.append(f"{f.name}: ImmD chỉ nhận jpg, png, pdf, gif, tif")
            continue
        if len(data) > MAX_FILE_BYTES:
            errors.append(f"{f.name}: {len(data) / 1024 / 1024:.1f}MB, ImmD cho tối đa 5MB")
            continue
        uploads.append(Upload(name, f.kind, file_type_of(f.kind, f.visit_index), data))

    uploads = merge_travel(uploads, errors)
    order = list(SLOTS)
    uploads.sort(key=lambda u: order.index(u.file_type))
    for file_type, (_, max_files) in SLOTS.items():
        n = sum(1 for u in uploads if u.file_type == file_type)
        if n > max_files:
            errors.append(f"Mục {file_type} có {n} file, ImmD cho tối đa {max_files} (gộp PDF)")
    for u in uploads:
        if u.file_type.startswith("VISIT_DOC_PROOF_") and int(u.file_type[-1]) > len(case.trip.previous_visits):
            errors.append(f"{u.name}: chứng minh chuyến đi số {u.file_type[-1]} nhưng chỉ khai "
                          f"{len(case.trip.previous_visits)} chuyến")
    if errors:
        raise RunHkError("Hồ sơ chưa đủ / file chưa đúng", 400, errors)
    return uploads


BLANK_DARK_SHARE = 0.001     # a page with fewer non-white pixels than this share (and no text) is blank


def is_blank_page(page) -> bool:
    """No text and (almost) nothing drawn: the empty last page Word often adds."""
    import fitz
    if page.get_text().strip():
        return False
    pix = page.get_pixmap(matrix=fitz.Matrix(0.3, 0.3), colorspace=fitz.csGRAY, alpha=False)
    samples = pix.samples
    dark = sum(1 for b in samples if b < 235)
    return dark <= len(samples) * BLANK_DARK_SHARE


def merge_pdf(parts: list[tuple[str, bytes]]) -> bytes:
    """One PDF from PDFs and images (jpg, png, gif, tif), pages in the given order, blank pages left out
    (all pages blank: kept as they are)."""
    import fitz
    out = fitz.open()
    try:
        for name, data in parts:
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else "pdf"
            src = fitz.open(stream=data, filetype="pdf" if ext == "pdf" else ext)
            try:
                if ext != "pdf":
                    pdf = src.convert_to_pdf()
                    src.close()
                    src = fitz.open(stream=pdf, filetype="pdf")
                out.insert_pdf(src)
            finally:
                src.close()
        blank = [i for i, page in enumerate(out) if is_blank_page(page)]
        if blank and len(blank) < out.page_count:
            out.delete_pages(blank)
        return out.tobytes(garbage=3, deflate=True)
    finally:
        out.close()


def merge_travel(uploads: list[Upload], errors: list[str]) -> list[Upload]:
    """Ticket(s) + hotel + itinerary -> one PDF uploaded as the ticket (see TRAVEL_MERGE)."""
    parts = sorted((u for u in uploads if u.kind in TRAVEL_MERGE), key=lambda u: TRAVEL_MERGE.index(u.kind))
    if len(parts) < 2 or parts[0].kind != "ve":
        return uploads
    try:
        data = merge_pdf([(u.name, u.data) for u in parts])
    except Exception as exc:  # noqa: BLE001 - a broken file is listed, not a 500
        errors.append(f"Không gộp được vé + phòng + lịch trình ({', '.join(u.name for u in parts)}): {exc.__class__.__name__}")
        return uploads
    name = parts[0].name.rsplit(".", 1)[0] + ".pdf"
    if len(data) > MAX_FILE_BYTES:
        errors.append(f"{name} (vé + phòng + lịch trình gộp): {len(data) / 1024 / 1024:.1f}MB, ImmD cho tối đa 5MB")
    merged = Upload(name, "ve", file_type_of("ve"), data)
    return [merged if u is parts[0] else u for u in uploads if u is parts[0] or u.kind not in TRAVEL_MERGE]


def signature_b64(case: HkCase, blobs: dict[str, bytes]) -> str:
    try:
        return base64.b64encode(images.signature_png(blobs[case.signature.name])).decode("ascii")
    except ValueError as exc:
        raise RunHkError(f"Chữ ký {case.signature.name}: {exc}") from exc


def add_itinerary(case: HkCase, blobs: dict[str, bytes]) -> tuple[HkCase, dict]:
    """Make the itinerary PDF unless the case has one. Returns (case with the file added, info)."""
    p = itinerary.plan(case)
    info = {"summary": itinerary.summary(case, p), "days": [d["title"] for d in p["days"]], "pdf": ""}
    if any(f.kind == "lich_trinh" for f in case.files):
        info["pdf"] = "(file lịch trình của hồ sơ)"
        return case, info
    name = itinerary.FILE_NAME
    while name in blobs:
        name = "tao_" + name
    try:
        pdf = itinerary.render_pdf(case, p)
    except Exception as exc:
        raise RunHkError(f"Không tạo được PDF lịch trình ({exc.__class__.__name__}: {exc})", 500,
                         step="itinerary") from exc
    blobs[name] = pdf
    try:
        out_dir = OUTPUT_ROOT / case.applicant.passport_no
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / name).write_bytes(pdf)
        out = out_dir / name
        info["pdf"] = out.relative_to(ROOT).as_posix() if ROOT in out.parents else str(out)
    except OSError:
        info["pdf"] = name
    case = case.model_copy(update={"files": [*case.files, CaseFile(name=name, kind="lich_trinh")]})
    return case, info


def _save_application(req: RunHkRequest, username: str, status: str, **values) -> int | None:
    """One row in hk_applications. A DB problem never hides the ImmD result: logged, returns None."""
    a = req.case.applicant
    try:
        house = req.case.house or current_house(required=False)
    except RuntimeError:
        house = req.case.house
    payload = {"case": req.case.model_dump(), "r2_folder": req.r2_folder, "local_folder": req.local_folder}
    try:
        return hk_application.finish_run({
            "job_id": req.case.job_id, "house": house, "created_by": username, "passport_no": a.passport_no,
            "full_name": full_name(a.surname, a.given_names), "email": a.email, "dob": a.dob,
            "passport_expiry": a.passport_expiry, "status": status, "payload_json": payload, **values,
        })
    except Exception as exc:  # noqa: BLE001 - the refNo must still reach the caller
        log_event({"event": "hk_application_db_failed", "passport": a.passport_no, "status": status,
                   "error": f"{exc.__class__.__name__}: {exc}"})
        return None


def _strip_thumbs(body: dict) -> dict:
    out = copy.deepcopy(body)
    for d in out.get("form1003A", {}).get("suppDocList", []):
        d["thumb"] = f"<{len(d.get('thumb', ''))} ký tự>"
    sig = out.get("form1003A", {}).get("signature")
    if sig:
        out["form1003A"]["signature"] = f"<PNG base64 {len(sig)} ký tự>"
    return out


# ---- run ----

def run(req: RunHkRequest, store: HkSessionStore) -> dict:
    case = req.case
    warnings = warnings_for(case)
    blobs = fetch_files(req)
    case, itin = add_itinerary(case, blobs)
    uploads = plan_uploads(case, blobs)
    signature = signature_b64(case, blobs)
    summary = [{"name": u.name, "kind": u.kind, "file_type": u.file_type, "bytes": len(u.data)} for u in uploads]

    if req.dry_run:
        trn, alt_trn = "0" * 16, "0" * 16
        if req.session_id:
            s = store.peek(req.session_id)
            if s and s.trn:
                trn, alt_trn = s.trn, s.alt_trn
        docs = [{"fullFilename": f"{u.file_type}#DRYRUN#{u.name}", "filename": u.name, "thumb": "",
                 "filesize": len(u.data), "docType": u.file_type} for u in uploads]
        body = _build(case, trn, alt_trn, docs)
        body["form1003A"]["signature"] = signature
        return {"dry_run": True, "warnings": warnings, "uploads": summary, "itinerary": itin,
                "preview": preview.build(body), "body": _strip_thumbs(body)}

    s = store.claim_for_run(req.session_id)
    uploaded = False
    try:
        client = s.client
        docs = []
        for u in uploads:
            slot_id, max_files = SLOTS[u.file_type]
            docs.append(client.upload_file(s.trn, s.alt_trn, filename=u.name, data=u.data, file_type=u.file_type,
                                           slot_id=slot_id, max_files=max_files))
            uploaded = True
        body = _build(case, s.trn, s.alt_trn, docs)
        client.draw_form_a(body)
        signing = copy.deepcopy(body)
        signing["form1003A"]["signature"] = signature
        signed = client.signing_form_a(signing)
        save_body = copy.deepcopy(signed)
        save_body.setdefault("applicationInfo", {})
        save_body["applicationInfo"]["readyToSave"] = True
        save_body["applicationInfo"]["newReference"] = True
        saved = client.save_case(save_body)
    except ImmdError as exc:
        store.finish_run(s, close=uploaded)
        log_event({"event": "hk_run_failed", "session": s.session_id, "step": exc.step, "error": exc.message,
                   "passport": case.applicant.passport_no})
        _save_application(req, s.username, "error", trn=s.trn, error=f"{exc.step}: {exc.message}")
        raise RunHkError(f"ImmD lỗi ở bước {exc.step}: {exc.message}"
                         + (" (phiên đã đóng, mở phiên mới để chạy lại)" if uploaded else ""), 502, step=exc.step) from exc
    except RunHkError:
        store.finish_run(s, close=uploaded)
        raise
    store.finish_run(s, close=True)
    info = saved.get("applicationInfo", {})
    result = {
        "dry_run": False, "ref_no": saved.get("refNo"), "save_expired_on": saved.get("saveExpiredOn", ""),
        "trn": s.trn, "ern": info.get("ern") or signed.get("form1003A", {}).get("ern", ""),
        "email": info.get("notificationEmail") or case.applicant.email, "warnings": warnings, "uploads": summary,
        "itinerary": itin,
    }
    result["db_id"] = _save_application(req, s.username, "saved", trn=s.trn, ern=result["ern"],
                                        ref_no=result["ref_no"] or "", save_expired_at=result["save_expired_on"])
    if result["db_id"] is None:
        result["warnings"] = [*warnings, "Đã lưu trên ImmD nhưng KHÔNG ghi được hk_applications: chép ref_no lại"]
    log_event({"event": "hk_run_saved", "session": s.session_id, "user": s.username, "ref_no": result["ref_no"],
               "trn": s.trn, "passport": case.applicant.passport_no, "job_id": case.job_id})
    return result


def _build(case: HkCase, trn: str, alt_trn: str, docs: list[dict]) -> dict:
    try:
        return build_draw_body(case, trn, alt_trn, docs)
    except FormError as exc:
        raise RunHkError("Dữ liệu không vừa form ImmD", 400, exc.errors) from exc


__all__ = ["run", "RunHkError", "plan_uploads", "fetch_files", "file_type_of", "SLOTS", "HkSessionError"]
