"""HK classify jobs (docs/hk_spec.md 3.1, HK-F3): /web/hk folder -> R2 -> n8n classifies + reads -> result.

1. The page creates a job (POST /web/hk/jobs) with the file list it checked (kind from the file name
   prefix, or "" = AI decides) and the customer form.
2. The page uploads each file (POST /web/hk/jobs/{id}/files) -> R2 <bucket>/hk_jobs/<job_id>/<name>.
3. Start (POST /web/hk/jobs/{id}/start) -> n8n webhook WF-HK-00 (N8N_HK_START_WEBHOOK_URL).
4. n8n WF-HK-01 reads GET /hk/jobs/{id}/ai-input: every page as a JPEG (<= 1280 px, base64), so n8n does not
   render PDFs; posts progress (/hk/jobs/{id}/progress) and the result (/hk/jobs/{id}/result).
5. The page polls GET /web/hk/jobs/{id}. Building the /run-hk body from the result is HK-F4.
"""
from __future__ import annotations

import base64
import io
import os
import re
import secrets
import string
from datetime import datetime, timezone
from typing import Any

import requests

from database.crud import hk_application, hk_job
from database.house import current_house
from hk.models import DEPOSIT_KINDS, FILE_KINDS, INCOME_KINDS, VISIT_KINDS
from utils.app_logging import log_event

MAX_FILES = 40
MAX_FILE_BYTES = 20 * 1024 * 1024
FILE_EXT = {"jpg", "jpeg", "png", "pdf", "gif", "tif", "tiff", "webp"}
AI_EDGE = 1280             # px, longest side of a page sent to AI
AI_QUALITY = 80
MAX_PAGES = 4              # first pages of a PDF sent to AI
CLASSIFY_PAGES = 2         # of those, pages used to classify a file without prefix

# kind the page may send (prefix of the file name, docs 3.1): every /run-hk kind + chu_ky
NAMED_KINDS = FILE_KINDS | {"signature"}
READ_KINDS = ({"passport", "cv", "cccd_truoc", "cccd_sau", "cccd", "don_nghi"}
              | INCOME_KINDS | DEPOSIT_KINDS | VISIT_KINDS)
STATUSES = ("uploading", "classifying", "done", "error")
_NAME_RE = re.compile(r"^[^/\\]{1,180}$")


class HkJobError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ext(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def new_job_id() -> str:
    return "hk-" + "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(8))


# ---- R2 (bucket of this instance) ----

def _r2():
    from utils.r2_env import build_r2_client
    return build_r2_client(log=False)


def r2_put(key: str, data: bytes, content_type: str = "") -> None:
    s3, config = _r2()
    s3.put_object(Bucket=config.bucket_name, Key=key, Body=data, ContentType=content_type or "application/octet-stream")


def r2_get(key: str) -> bytes:
    s3, config = _r2()
    return s3.get_object(Bucket=config.bucket_name, Key=key)["Body"].read()


# ---- jobs ----

def load(job_id: str, username: str = "", is_admin: bool = True) -> dict[str, Any]:
    job = hk_job.get_job(str(job_id or ""))
    if not job or (not is_admin and job.get("created_by") != username):
        raise HkJobError("Không có job này", 404)
    return job


def create_job(username: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Check the file list + form sent by /web/hk and save the job. Returns {job_id, prefix}."""
    folder = str(payload.get("folder") or "").strip()[:120]
    files = payload.get("files")
    if not isinstance(files, list) or not files:
        raise HkJobError("Chưa có file nào")
    if len(files) > MAX_FILES:
        raise HkJobError(f"Tối đa {MAX_FILES} file một hồ sơ")
    seen, clean, errors = set(), [], []
    for f in files:
        name = str((f or {}).get("name") or "").strip()
        kind = str((f or {}).get("kind") or "").strip().lower()
        size = int((f or {}).get("bytes") or 0)
        if not _NAME_RE.match(name) or name.startswith(".") or name in (".", ".."):
            errors.append(f"Tên file không hợp lệ: {name or '(trống)'}")
            continue
        if name.lower() in seen:
            errors.append(f"Trùng tên file: {name}")
        seen.add(name.lower())
        if _ext(name) not in FILE_EXT:
            errors.append(f"{name}: định dạng không nhận")
        if not 0 < size <= MAX_FILE_BYTES:
            errors.append(f"{name}: cỡ file không hợp lệ (tối đa 20MB)")
        if kind and kind not in NAMED_KINDS:
            errors.append(f"{name}: loại không biết ({kind})")
        clean.append({"name": name, "bytes": size, "kind": kind})
    kinds = [f["kind"] for f in clean]
    if kinds.count("photo") != 1:
        errors.append("Cần đúng 1 ảnh thẻ (anh_the)")
    if kinds.count("signature") != 1:
        errors.append("Cần đúng 1 ảnh chữ ký (chu_ky)")
    form = payload.get("form") if isinstance(payload.get("form"), dict) else {}
    if errors:
        raise HkJobError("; ".join(errors[:10]))
    job_id = new_job_id()
    prefix = f"hk_jobs/{job_id}/"
    hk_job.create_job(job_id, {"created_by": username, "house": current_house(required=False), "folder": folder,
                               "prefix": prefix, "status": "uploading",
                               "draft_json": {"folder": folder, "files": clean, "form": form},
                               "uploaded_json": [], "steps_json": [{"step": "created", "message": "Tạo job", "at": _now()}]})
    log_event({"event": "hk_job_created", "job_id": job_id, "user": username, "files": len(clean)})
    return {"job_id": job_id, "prefix": prefix}


def upload_file(job: dict[str, Any], name: str, data: bytes, content_type: str = "") -> dict[str, Any]:
    if job["status"] != "uploading":
        raise HkJobError("Job đã gửi, không tải thêm file được", 409)
    names = {f["name"] for f in job["draft_json"].get("files", [])}
    if name not in names:
        raise HkJobError(f"File {name} không có trong danh sách của job")
    if not data or len(data) > MAX_FILE_BYTES:
        raise HkJobError(f"{name}: file rỗng hoặc quá 20MB")
    r2_put(job["prefix"] + name, data, content_type)
    uploaded = sorted(set(job.get("uploaded_json") or []) | {name})
    hk_job.update_job(job["job_id"], {"uploaded_json": uploaded})
    return {"uploaded": len(uploaded), "total": len(names)}


def start(job: dict[str, Any], staff_code: str) -> dict[str, Any]:
    """All files on R2 -> call the n8n webhook of WF-HK-00."""
    if job["status"] != "uploading":
        raise HkJobError("Job đã gửi rồi", 409)
    missing = sorted({f["name"] for f in job["draft_json"].get("files", [])} - set(job.get("uploaded_json") or []))
    if missing:
        raise HkJobError("Chưa tải lên: " + ", ".join(missing[:10]))
    url = os.getenv("N8N_HK_START_WEBHOOK_URL", "").strip()
    if not url:
        raise HkJobError("Chưa cấu hình N8N_HK_START_WEBHOOK_URL trong .env", 500)
    body = {"job_id": job["job_id"], "staff": str(staff_code or "").upper(), "house": job.get("house", ""),
            "api_port": os.getenv("PORT", "10000").strip() or "10000", "prefix": job["prefix"],
            "files": len(job["draft_json"].get("files", []))}
    try:
        resp = requests.post(url, json=body, headers={"X-Api-Key": os.getenv("VISA_API_KEY", "").strip()}, timeout=20)
    except requests.RequestException as exc:
        raise HkJobError(f"Không gọi được n8n: {exc.__class__.__name__}", 502) from exc
    if resp.status_code >= 400:
        raise HkJobError(f"n8n trả lỗi {resp.status_code}: {resp.text[:200]}", 502)
    hk_job.update_job(job["job_id"], {"status": "classifying"})
    hk_job.add_step(job["job_id"], {"step": "sent", "message": "Đã gửi n8n", "at": _now()})
    log_event({"event": "hk_job_started", "job_id": job["job_id"], "staff": body["staff"]})
    return {"status": "classifying"}


# ---- pages for AI (n8n WF-HK-01) ----

def _jpeg(img) -> bytes:
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L"):
        bg = Image.new("RGB", img.size, "white")
        bg.paste(img, mask=img.convert("RGBA").split()[-1])
        img = bg
    img = img.convert("RGB")
    img.thumbnail((AI_EDGE, AI_EDGE))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=AI_QUALITY)
    return out.getvalue()


def ai_pages(name: str, data: bytes, max_pages: int = MAX_PAGES) -> list[bytes]:
    """Each page of a PDF (first max_pages) or the image itself as a JPEG <= AI_EDGE px. Raises ValueError."""
    from PIL import Image
    if _ext(name) == "pdf":
        import fitz
        try:
            doc = fitz.open(stream=data, filetype="pdf")
        except Exception as exc:  # noqa: BLE001 - any broken PDF
            raise ValueError("PDF không mở được") from exc
        pages = []
        with doc:
            for page in list(doc)[:max_pages]:
                zoom = min(2.0, AI_EDGE / max(page.rect.width, page.rect.height, 1))
                pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
                pages.append(_jpeg(Image.frombytes("RGB", (pix.width, pix.height), pix.samples)))
        if not pages:
            raise ValueError("PDF không có trang nào")
        return pages
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as exc:  # noqa: BLE001
        raise ValueError("Không đọc được ảnh") from exc
    return [_jpeg(img)]


def needs_of(kind: str, name: str) -> str:
    """classify (no prefix) | read (AI reads it) | photo (n8n turns it into a JPEG) | none."""
    if not kind:
        return "classify"
    if kind == "photo":
        return "none" if _ext(name) in ("jpg", "jpeg") else "photo"
    return "read" if kind in READ_KINDS else "none"


def ai_input(job: dict[str, Any]) -> dict[str, Any]:
    """What n8n WF-HK-01 works on: one entry per file, pages as base64 JPEG."""
    out = []
    for i, f in enumerate(job["draft_json"].get("files", [])):
        name, kind = f["name"], f.get("kind", "")
        entry = {"index": i, "name": name, "kind": kind, "ext": _ext(name), "needs": needs_of(kind, name),
                 "pages": [], "original": "", "error": ""}
        if entry["needs"] == "none":
            out.append(entry)
            continue
        try:
            data = r2_get(job["prefix"] + name)
        except Exception as exc:  # noqa: BLE001
            entry.update(error=f"Không tải được file trên R2 ({exc.__class__.__name__})", needs="none")
            out.append(entry)
            continue
        if entry["needs"] == "photo":
            entry["original"] = base64.b64encode(data).decode()
        else:
            try:
                entry["pages"] = [base64.b64encode(p).decode() for p in ai_pages(name, data)]
            except ValueError as exc:
                entry.update(error=str(exc), needs="none")
        out.append(entry)
    return {"job_id": job["job_id"], "prefix": job["prefix"], "house": job.get("house", ""),
            "classify_pages": CLASSIFY_PAGES, "files": out}


# ---- from n8n ----

def add_progress(job: dict[str, Any], step: str, message: str) -> None:
    step = str(step or "").strip()[:40] or "info"
    message = str(message or "").strip()[:1000]
    hk_job.add_step(job["job_id"], {"step": step, "message": message, "at": _now()})
    if step == "error":
        hk_job.update_job(job["job_id"], {"status": "error", "error": message})


def save_result(job: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """n8n result: {files: [{name, kind, by, confidence, data, error}], notes: [..]}. Unknown kinds -> khac."""
    names = {f["name"] for f in job["draft_json"].get("files", [])}
    files = payload.get("files")
    if not isinstance(files, list):
        raise HkJobError("Thiếu files")
    clean = []
    for f in files:
        if not isinstance(f, dict):
            continue
        name = str(f.get("name") or "")
        kind = str(f.get("kind") or "").strip().lower()
        if name not in names and str(f.get("renamed_from") or "") not in names:
            continue                                   # only files of this job (photo: renamed_from = original)
        clean.append({
            "name": name, "renamed_from": str(f.get("renamed_from") or ""),
            "kind": kind if kind in NAMED_KINDS else "khac",
            "by": str(f.get("by") or ""), "confidence": float(f.get("confidence") or 0),
            "data": f.get("data") if isinstance(f.get("data"), dict) else {},
            "error": str(f.get("error") or "")[:500],
        })
    notes = [str(x)[:300] for x in (payload.get("notes") or []) if x][:50]
    result = {"files": clean, "notes": notes, "received_at": _now()}
    hk_job.update_job(job["job_id"], {"result_json": result, "status": "done"})
    hk_job.add_step(job["job_id"], {"step": "done", "message": f"Đã đọc {len(clean)} file", "at": _now()})
    log_event({"event": "hk_job_done", "job_id": job["job_id"], "files": len(clean)})
    save_customer(job, clean)
    return result


def save_customer(job: dict[str, Any], files: list[dict[str, Any]]) -> int | None:
    """What n8n read about the customer -> history row (hk_applications, status draft) right away:
    name, date of birth, passport, email of the form. Later reads only fill empty columns.
    A DB problem never breaks the job: logged, returns None."""
    p = next((f.get("data") or {} for f in files if f.get("kind") == "passport" and not f.get("error")), {})
    form = (job.get("draft_json") or {}).get("form") or {}
    name = " ".join(x for x in (str(p.get("surname") or "").strip(), str(p.get("given_names") or "").strip()) if x)
    try:
        return hk_application.save_draft({
            "job_id": job["job_id"], "house": job.get("house", ""), "created_by": job.get("created_by", ""),
            "passport_no": p.get("passport_no", ""), "full_name": name, "dob": p.get("dob", ""),
            "passport_expiry": p.get("passport_expiry", ""), "email": (form.get("applicant") or {}).get("email", ""),
        })
    except Exception as exc:  # noqa: BLE001
        log_event({"event": "hk_customer_save_failed", "job_id": job["job_id"], "error": f"{exc.__class__.__name__}: {exc}"})
        return None


def public(job: dict[str, Any]) -> dict[str, Any]:
    """Job as the page shows it."""
    draft = job.get("draft_json") or {}
    return {"job_id": job["job_id"], "status": job["status"], "folder": job.get("folder", ""),
            "created_by": job.get("created_by", ""), "created_at": job.get("created_at", ""),
            "files": len(draft.get("files", [])), "uploaded": len(job.get("uploaded_json") or []),
            "steps": job.get("steps_json") or [], "result": job.get("result_json") or {},
            "error": job.get("error", "")}
