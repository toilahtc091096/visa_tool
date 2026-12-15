"""/web/hk: Hong Kong page and its ImmD session endpoints (docs/hk_spec.md section 9).

Under /web, so the access guard lets it through; every endpoint checks the user's own key
(X-Api-Key of the /web login), like the other /web endpoints.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import HTMLResponse, Response

from pydantic import ValidationError

from database.crud.web_user import get_web_user_by_api_key
from hk import run as hk_run
from hk import session as hk_session
from hk.models import RunHkRequest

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
