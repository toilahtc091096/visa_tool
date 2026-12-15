"""ImmD sessions opened from /web/hk (plan B, docs/hk_spec.md section 9).

start()           server takes a ticket and a captcha, gives the image to the page
submit_captcha()  staff typed the code: validate, then take the application numbers (trn, altTrn)
A background thread renews the tickets every RENEW_EVERY seconds and releases the ones
idle for IDLE_LIMIT seconds. Sessions live in this process only (one instance per house).
"""
from __future__ import annotations

import base64
import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

from hk.immd_client import ImmdClient, ImmdError
from utils.app_logging import log_event

RENEW_EVERY = 7 * 60          # the browser renews about every 8 minutes
IDLE_LIMIT = 30 * 60
MAX_PER_USER = 3
MAX_CAPTCHA_TRIES = 5

STATE_CAPTCHA = "captcha"     # waiting for the code
STATE_READY = "ready"         # captcha passed, trn taken: the form can be filled
STATE_RUNNING = "running"     # /run-hk is uploading / saving with this session
STATE_CLOSED = "closed"


class HkSessionError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


@dataclass
class HkSession:
    session_id: str
    username: str
    client: ImmdClient
    captcha_id: str = ""
    state: str = STATE_CAPTCHA
    trn: str = ""
    alt_trn: str = ""
    tries: int = 0
    created_at: float = field(default_factory=time.time)
    last_used: float = field(default_factory=time.time)
    last_renew: float = field(default_factory=time.time)
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def public(self) -> dict:
        return {"session_id": self.session_id, "state": self.state, "trn": self.trn,
                "created_at": int(self.created_at), "idle_seconds": int(time.time() - self.last_used),
                "expires_in": max(0, int(IDLE_LIMIT - (time.time() - self.last_used)))}


def _image_data_url(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")


class HkSessionStore:
    def __init__(self, client_factory: Callable[[], ImmdClient] = ImmdClient, clock: Callable[[], float] = time.time):
        self._factory = client_factory
        self._clock = clock
        self._sessions: dict[str, HkSession] = {}
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    # ---- lookup ----

    def get(self, session_id: str, username: str, is_admin: bool = False) -> HkSession:
        with self._lock:
            s = self._sessions.get(session_id)
        if not s or s.state == STATE_CLOSED or (s.username != username and not is_admin):
            raise HkSessionError("Phiên khai không tồn tại hoặc đã đóng, hãy bấm Bắt đầu khai lại", 404)
        return s

    def list_for(self, username: str, is_admin: bool = False) -> list[dict]:
        with self._lock:
            items = [s for s in self._sessions.values() if s.state != STATE_CLOSED and (is_admin or s.username == username)]
        return [{**s.public(), "username": s.username} for s in sorted(items, key=lambda x: x.created_at)]

    # ---- flow ----

    def start(self, username: str) -> dict:
        with self._lock:
            open_count = sum(1 for s in self._sessions.values() if s.username == username and s.state != STATE_CLOSED)
        if open_count >= MAX_PER_USER:
            raise HkSessionError(f"Bạn đang mở {open_count} phiên khai; đóng bớt rồi mở phiên mới")
        client = self._factory()
        try:
            client.open_ticket()
            client.renew_ticket()
            captcha_id = client.new_captcha()
            image = client.captcha_image(captcha_id)
        except ImmdError as exc:
            self._safe_release(client)
            raise HkSessionError(f"Không mở được phiên ImmD ({exc.message})", 502) from exc
        now = self._clock()
        s = HkSession(session_id=secrets.token_urlsafe(12), username=username, client=client, captcha_id=captcha_id,
                      created_at=now, last_used=now, last_renew=now)
        with self._lock:
            self._sessions[s.session_id] = s
        self._ensure_keeper()
        log_event({"event": "hk_session_start", "user": username, "session": s.session_id})
        return {**s.public(), "captcha_image": _image_data_url(image)}

    def refresh_captcha(self, session_id: str, username: str) -> dict:
        s = self.get(session_id, username)
        with s.lock:
            if s.state != STATE_CAPTCHA:
                raise HkSessionError("Phiên này đã qua captcha")
            try:
                image = s.client.captcha_image(s.captcha_id, reload=True)
            except ImmdError as exc:
                raise HkSessionError(f"Không lấy được ảnh captcha ({exc.message})", 502) from exc
            s.last_used = self._clock()
        return {**s.public(), "captcha_image": _image_data_url(image)}

    def submit_captcha(self, session_id: str, username: str, code: str) -> dict:
        code = (code or "").strip()
        if not code:
            raise HkSessionError("Hãy gõ mã captcha")
        s = self.get(session_id, username)
        with s.lock:
            if s.state == STATE_READY:
                return s.public()
            s.last_used = self._clock()
            s.tries += 1
            try:
                ok = s.client.validate_captcha(s.captcha_id, code)
                if not ok:
                    if s.tries >= MAX_CAPTCHA_TRIES:
                        self._close_locked(s, "too_many_captcha")
                        raise HkSessionError("Sai captcha quá nhiều lần; phiên đã đóng, hãy bấm Bắt đầu khai lại")
                    image = s.client.captcha_image(s.captcha_id, reload=True)
                    return {**s.public(), "ok": False, "error": "Sai mã captcha, gõ lại mã trong ảnh mới",
                            "captcha_image": _image_data_url(image)}
                s.trn, s.alt_trn = s.client.new_trn()
            except ImmdError as exc:
                raise HkSessionError(f"ImmD lỗi ở bước {exc.step}: {exc.message}", 502) from exc
            s.state = STATE_READY
        log_event({"event": "hk_session_ready", "user": username, "session": session_id, "trn": s.trn})
        return {**s.public(), "ok": True}

    # ---- used by /run-hk (shared key, so no owner check) ----

    def peek(self, session_id: str) -> HkSession | None:
        with self._lock:
            s = self._sessions.get(session_id)
        return s if s and s.state != STATE_CLOSED else None

    def claim_for_run(self, session_id: str) -> HkSession:
        """The session, marked running; only one run per session, and only after the captcha."""
        s = self.peek(session_id)
        if not s:
            raise HkSessionError("Phiên khai không tồn tại hoặc đã đóng; mở phiên mới ở /web/hk", 404)
        with s.lock:
            if s.state == STATE_RUNNING:
                raise HkSessionError("Phiên này đang chạy một hồ sơ", 409)
            if s.state != STATE_READY:
                raise HkSessionError("Phiên chưa qua captcha; gõ captcha ở /web/hk trước", 409)
            s.state = STATE_RUNNING
            s.last_used = self._clock()
        return s

    def finish_run(self, s: HkSession, close: bool) -> None:
        with s.lock:
            s.last_used = self._clock()
            if close:
                self._close_locked(s, "run_finished")
            elif s.state == STATE_RUNNING:
                s.state = STATE_READY

    def close(self, session_id: str, username: str, is_admin: bool = False) -> None:
        s = self.get(session_id, username, is_admin)
        with s.lock:
            self._close_locked(s, "closed_by_user")

    # ---- keeper ----

    def tick(self) -> None:
        """Renew busy tickets, release idle ones. Called by the keeper thread (and by tests)."""
        now = self._clock()
        with self._lock:
            sessions = [s for s in self._sessions.values() if s.state != STATE_CLOSED]
        for s in sessions:
            if not s.lock.acquire(blocking=False):
                continue
            try:
                if now - s.last_used >= IDLE_LIMIT:
                    self._close_locked(s, "idle")
                elif now - s.last_renew >= RENEW_EVERY:
                    try:
                        s.client.renew_ticket()
                        s.last_renew = now
                    except ImmdError as exc:
                        log_event({"event": "hk_session_renew_failed", "session": s.session_id, "error": exc.message})
            finally:
                s.lock.release()
        with self._lock:
            for sid in [sid for sid, s in self._sessions.items() if s.state == STATE_CLOSED and now - s.last_used > 3600]:
                del self._sessions[sid]

    def _ensure_keeper(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._thread = threading.Thread(target=self._keeper_loop, name="hk-session-keeper", daemon=True)
            self._thread.start()

    def _keeper_loop(self) -> None:
        while True:
            time.sleep(60)
            try:
                self.tick()
            except Exception as exc:  # the keeper must not die
                log_event({"event": "hk_session_keeper_error", "error": str(exc)})

    def _close_locked(self, s: HkSession, reason: str) -> None:
        if s.state == STATE_CLOSED:
            return
        s.state = STATE_CLOSED
        self._safe_release(s.client)
        log_event({"event": "hk_session_closed", "session": s.session_id, "user": s.username, "reason": reason})

    @staticmethod
    def _safe_release(client: ImmdClient) -> None:
        try:
            client.release_ticket()
        except ImmdError:
            pass


store = HkSessionStore()
