"""/web/hk: Hong Kong page and its ImmD session endpoints (docs/hk_spec.md section 9).

Under /web, so the access guard lets it through; every endpoint checks the user's own key
(X-Api-Key of the /web login), like the other /web endpoints.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from pydantic import ValidationError

from database.crud import hk_application, hk_job
from database.crud.web_user import get_web_user_by_api_key
from hk import case_builder
from hk import jobs as hk_jobs
from hk import run as hk_run
from hk import session as hk_session
from hk.immd_client import TICKET_URL
from hk.models import RunHkRequest
from utils.app_logging import log_event

router = APIRouter()
_PAGE = Path(__file__).resolve().parent.parent / "web" / "hk.html"


def _user(request: Request) -> dict[str, Any]:
    user = get_web_user_by_api_key(request.headers.get("x-api-key", ""))
    if not user:
        raise HTTPException(status_code=401, detail={"ok": False, "error": "Phiên đăng nhập không hợp lệ, hãy đăng nhập lại ở /web"})
    return user


def _is_admin(user: dict) -> bool:
    return user.get("staff_code") == "ADMIN"


def _call(fn, *args):
    try:
        return fn(*args)
    except hk_session.HkSessionError as exc:
        raise HTTPException(status_code=exc.status, detail={"ok": False, "error": exc.message})


@router.get("/web/hk")
def hk_page():
    return HTMLResponse(_PAGE.read_text(encoding="utf-8"))


@router.get("/web/hk/immd")
def hk_immd_open():
    """Link "Mở trang ImmD": the ImmD ticket gate, which gives a NEW ticketId on every visit and sends the
    browser to the 1003A page (then Retrieve Saved Application with ref_no + date of birth). Never cached."""
    return RedirectResponse(TICKET_URL, status_code=302, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.get("/web/hk/sessions")
def hk_sessions(request: Request):
    user = _user(request)
    return {"ok": True, "user": user["username"], "sessions": hk_session.store.list_for(user["username"], _is_admin(user))}


@router.post("/web/hk/session/start")
def hk_session_start(request: Request):
    user = _user(request)
    return {"ok": True, **_call(hk_session.store.start, user["username"])}


@router.get("/web/hk/session/{session_id}")
def hk_session_status(request: Request, session_id: str):
    user = _user(request)
    s = _call(hk_session.store.get, session_id, user["username"], _is_admin(user))
    return {"ok": True, **s.public()}


@router.post("/web/hk/session/{session_id}/captcha/refresh")
def hk_captcha_refresh(request: Request, session_id: str):
    user = _user(request)
    return {"ok": True, **_call(hk_session.store.refresh_captcha, session_id, user["username"])}


@router.post("/web/hk/session/{session_id}/captcha")
def hk_captcha_submit(request: Request, session_id: str, payload: dict[str, Any] = Body(...)):
    user = _user(request)
    result = _call(hk_session.store.submit_captcha, session_id, user["username"], str(payload.get("code", "")))
    return {"ok": True, **result}


def _request(payload: dict[str, Any]) -> RunHkRequest:
    try:
        return RunHkRequest.model_validate(payload)
    except ValidationError as exc:
        errors = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
        raise HTTPException(status_code=400, detail={"ok": False, "error": "Body /run-hk không hợp lệ", "errors": errors})


@router.post("/web/hk/preview")
def hk_preview(request: Request, payload: dict[str, Any] = Body(...)):
    """Same body as /run-hk, always a dry run, with the user's own key: the preview table of /web/hk."""
    user = _user(request)
    payload = {**payload, "dry_run": True}
    req = _request(payload)
    if req.session_id:
        _call(hk_session.store.get, req.session_id, user["username"], _is_admin(user))
    try:
        return {"ok": True, **hk_run.run(req, hk_session.store)}
    except hk_run.RunHkError as exc:
        raise HTTPException(status_code=exc.status, detail={"ok": False, "error": exc.message, "errors": exc.errors,
                                                            "step": exc.step})


@router.post("/web/hk/run")
def hk_run_real(request: Request, payload: dict[str, Any] = Body(...)):
    """Tab "Chạy thật" of /web/hk: the same body as the curl to /run-hk, run with the user's own key
    (like /web/run for China), always a real run, on a session of this user."""
    user = _user(request)
    if not str(payload.get("session_id") or "").strip():
        raise HTTPException(status_code=400, detail={"ok": False, "error": "Chưa có session_id: mở phiên ImmD (Bắt đầu khai + captcha) rồi chạy"})
    req = _request({**payload, "dry_run": False})
    _call(hk_session.store.get, req.session_id, user["username"], _is_admin(user))
    log_event({"event": "web_hk_run", "user": user["username"], "session": req.session_id,
               "passport": req.case.applicant.passport_no, "edit": bool(req.edit)})
    try:
        return {"ok": True, **hk_run.run(req, hk_session.store)}
    except hk_run.RunHkError as exc:
        raise HTTPException(status_code=exc.status, detail={"ok": False, "error": exc.message, "errors": exc.errors,
                                                            "step": exc.step})
    except hk_session.HkSessionError as exc:
        raise HTTPException(status_code=exc.status, detail={"ok": False, "error": exc.message})


@router.get("/web/hk/itinerary/{passport_no}")
def hk_itinerary_pdf(request: Request, passport_no: str):
    """The itinerary PDF made by the last /run-hk of this passport (resources/hongkong/output/)."""
    _user(request)
    if not passport_no.isalnum():
        raise HTTPException(status_code=400, detail={"ok": False, "error": "Số hộ chiếu không hợp lệ"})
    pdf = hk_run.OUTPUT_ROOT / passport_no.upper() / "lich_trinh.pdf"
    if not pdf.is_file():
        raise HTTPException(status_code=404, detail={"ok": False, "error": "Chưa có PDF lịch trình, bấm Xem trước"})
    return Response(pdf.read_bytes(), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="lich_trinh_{passport_no.upper()}.pdf"'})


SAVE_DAYS = 14          # ImmD keeps a saved (not submitted) application 14 days (docs/hk_spec.md 6.7)
SOON_DAYS = 3           # the page paints the row red from here


def _parse_day(value: str) -> date | None:
    """saveExpiredOn as ImmD sends it (YYYYMMDD in the mock; not yet seen live), or a date typed by staff."""
    text = str(value or "").strip()
    for fmt in ("%Y%m%d", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    return None


def _with_expiry(row: dict[str, Any], today: date) -> dict[str, Any]:
    """expires_on (YYYY-MM-DD), days_left, expiry_estimated: from save_expired_at, else created_at + 14 days."""
    row = dict(row)
    day, estimated = _parse_day(row.get("save_expired_at", "")), False
    if day is None and row.get("ref_no") and row.get("created_at"):
        try:
            day, estimated = datetime.fromisoformat(row["created_at"]).date() + timedelta(days=SAVE_DAYS), True
        except ValueError:
            day = None
    row["expires_on"] = day.isoformat() if day else ""
    row["days_left"] = (day - today).days if day else None
    row["expiry_estimated"] = estimated
    return row


@router.get("/web/hk/applications")
def hk_applications(request: Request, q: str = ""):
    """Applications saved on ImmD by /run-hk (hk_applications), newest first. Every staff member sees all rows,
    so a colleague can take over a case; editing is for the person who ran it or an admin."""
    user = _user(request)
    today = date.today()
    rows = [_with_expiry(r, today) for r in hk_application.list_applications(q)]
    return {"ok": True, "user": user["username"], "is_admin": _is_admin(user), "soon_days": SOON_DAYS,
            "applications": rows}


@router.post("/web/hk/applications/{app_id}")
def hk_application_update(request: Request, app_id: int, payload: dict[str, Any] = Body(...)):
    """Change ref_no (new code after another Save and Exit on ImmD: expiry restarts at today + 14 days unless
    save_expired_at is given), save_expired_at, or status (saved / submitted / error)."""
    user = _user(request)
    row = hk_application.get_application(app_id)
    if not row:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "Không có hồ sơ này"})
    if row.get("created_by") != user["username"] and not _is_admin(user):
        raise HTTPException(status_code=403, detail={"ok": False, "error": f"Hồ sơ của {row.get('created_by')}: chỉ người chạy hoặc admin được sửa"})
    changes: dict[str, Any] = {}
    if "ref_no" in payload:
        ref = str(payload.get("ref_no") or "").strip()
        if not ref.isalnum():
            raise HTTPException(status_code=400, detail={"ok": False, "error": "Mã ref_no chỉ gồm chữ và số"})
        changes["ref_no"] = ref
        if ref != row.get("ref_no") and "save_expired_at" not in payload:
            changes["save_expired_at"] = (date.today() + timedelta(days=SAVE_DAYS)).strftime("%Y%m%d")
        if row.get("status") == "draft" and "status" not in payload:
            changes["status"] = "saved"           # staff saved it on ImmD by hand and typed the code
    if "save_expired_at" in payload:
        day = _parse_day(payload.get("save_expired_at"))
        if day is None:
            raise HTTPException(status_code=400, detail={"ok": False, "error": "Hạn lưu phải dạng DD/MM/YYYY"})
        changes["save_expired_at"] = day.strftime("%Y%m%d")
    if "status" in payload:
        changes["status"] = str(payload.get("status") or "")
    if not changes:
        raise HTTPException(status_code=400, detail={"ok": False, "error": "Không có gì để sửa"})
    try:
        updated = hk_application.update_application(app_id, changes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"ok": False, "error": str(exc)})
    log_event({"event": "hk_application_updated", "id": app_id, "user": user["username"], "changes": changes})
    updated.pop("payload_json", None)
    return {"ok": True, "application": _with_expiry(updated, date.today())}


@router.get("/web/hk/applications/{app_id}/edit-body")
def hk_application_edit_body(request: Request, app_id: int):
    """/run-hk body to edit this saved application (docs/hk_spec.md 6.7.2): the case of its last run
    + "edit": {"ref_no"}, dry run. Staff changes the case, previews (with a session: what changes), then runs."""
    _user(request)
    row = hk_application.get_application(app_id)
    if not row:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "Không có hồ sơ này"})
    payload = row.get("payload_json") or {}
    if not row.get("ref_no") or not payload.get("case"):
        raise HTTPException(status_code=400, detail={"ok": False, "error": "Hồ sơ chưa lưu trên ImmD (chưa có ref_no) hoặc không có body cũ"})
    body = {"session_id": "", "dry_run": True, "edit": {"ref_no": row["ref_no"]}}
    body.update({k: payload[k] for k in ("r2_folder", "local_folder") if payload.get(k)})
    body["case"] = payload["case"]
    return {"ok": True, "body": body}


# ---- classify jobs: /web/hk folder -> R2 -> n8n (hk/jobs.py, docs/hk_spec.md HK-F3) ----

def _job_call(fn, *args):
    try:
        return fn(*args)
    except hk_jobs.HkJobError as exc:
        raise HTTPException(status_code=exc.status, detail={"ok": False, "error": exc.message})


def _my_job(request: Request, job_id: str) -> tuple[dict, dict]:
    user = _user(request)
    return user, _job_call(hk_jobs.load, job_id, user["username"], _is_admin(user))


@router.post("/web/hk/jobs")
def hk_job_create(request: Request, payload: dict[str, Any] = Body(...)):
    user = _user(request)
    return {"ok": True, **_job_call(hk_jobs.create_job, user["username"], payload)}


@router.get("/web/hk/jobs")
def hk_job_list(request: Request):
    user = _user(request)
    return {"ok": True, "jobs": hk_job.list_jobs("" if _is_admin(user) else user["username"])}


@router.post("/web/hk/jobs/{job_id}/files")
async def hk_job_upload(request: Request, job_id: str, file: UploadFile = File(...)):
    _, job = _my_job(request, job_id)
    data = await file.read()
    name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    return {"ok": True, **_job_call(hk_jobs.upload_file, job, name, data, file.content_type or "")}


@router.post("/web/hk/jobs/{job_id}/start")
def hk_job_start(request: Request, job_id: str):
    user, job = _my_job(request, job_id)
    return {"ok": True, **_job_call(hk_jobs.start, job, user.get("staff_code") or user["username"])}


@router.get("/web/hk/jobs/{job_id}")
def hk_job_status(request: Request, job_id: str):
    _, job = _my_job(request, job_id)
    return {"ok": True, **hk_jobs.public(job)}


@router.post("/web/hk/jobs/{job_id}/case")
def hk_job_case(request: Request, job_id: str):
    """Body of /run-hk (dry run) from the job: form + what n8n read + the system's ticket / hotel (HK-F4)."""
    _, job = _my_job(request, job_id)
    out = _job_call(case_builder.build, job)
    if out["system_files"]:
        try:
            case_builder.put_system_files(job, out["system_files"], out["body"].get("case"))
        except Exception as exc:          # R2 down: the body is still worth showing
            out["notes"].append(f"Chưa chép được vé / phòng của hệ thống lên R2 ({exc.__class__.__name__})")
    log_event({"event": "hk_job_case", "job_id": job_id, "missing": len(out["missing"])})
    return {"ok": True, **out}


# n8n side (outside /web: the access guard asks for the shared X-Api-Key)
@router.get("/hk/jobs/{job_id}/ai-input")
def hk_job_ai_input(job_id: str):
    job = _job_call(hk_jobs.load, job_id)
    return {"ok": True, **hk_jobs.ai_input(job)}


@router.post("/hk/jobs/{job_id}/progress")
def hk_job_progress(job_id: str, payload: dict[str, Any] = Body(...)):
    job = _job_call(hk_jobs.load, job_id)
    hk_jobs.add_progress(job, payload.get("step", ""), payload.get("message", ""))
    return {"ok": True}


@router.post("/hk/jobs/{job_id}/result")
def hk_job_result(job_id: str, payload: dict[str, Any] = Body(...)):
    job = _job_call(hk_jobs.load, job_id)
    result = _job_call(hk_jobs.save_result, job, payload)
    return {"ok": True, "files": len(result["files"])}


@router.post("/run-hk")
def run_hk(payload: dict[str, Any] = Body(...)):
    """Outside /web: the access guard asks for the shared X-Api-Key, as for /run.
    dry_run (default true) only checks and builds the form; dry_run=false saves the application on ImmD."""
    req = _request(payload)
    try:
        return {"ok": True, **hk_run.run(req, hk_session.store)}
    except hk_run.RunHkError as exc:
        raise HTTPException(status_code=exc.status, detail={"ok": False, "error": exc.message, "errors": exc.errors,
                                                            "step": exc.step})
    except hk_session.HkSessionError as exc:
        raise HTTPException(status_code=exc.status, detail={"ok": False, "error": exc.message})


@router.post("/web/hk/session/{session_id}/close")
def hk_session_close(request: Request, session_id: str):
    user = _user(request)
    _call(hk_session.store.close, session_id, user["username"], _is_admin(user))
    return {"ok": True}
