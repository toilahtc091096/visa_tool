"""HTTP calls to the ImmD e-Services (visit visa, form ID 1003A), as the browser makes them.

What and why: docs/hk_spec.md section 6. No API key and no cookie: every API call carries the
`ticketId` header, a ticket from the surge-control gate. The captcha is typed by a person once
per ticket (this module never solves it).
"""
from __future__ import annotations

import base64
import json
import re
import time
from typing import Any
from urllib.parse import parse_qs, urlparse

import requests

TICKET_URL = (
    "https://eservices.es2.immd.gov.hk/surgecontrolgate/ticket/getTicketGet"
    "?svcId=838&applicationId=838&language=en&country=US&appType=VT"
)
WEB = "https://webapp.es2.immd.gov.hk"
API = WEB + "/applies2-services/eservice2/"
CAPTCHA = WEB + "/common-services/captcha_4_0_beta_3_5/"
APP_ID = "838"
CLIENT_PAGE = WEB + "/applies2-client/visa-app-duet/en-US/"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
# Sent by the ImmD Angular app on every API call (yes, as request headers).
_APP_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Origin, X-Requested-With,Content-Type,Accept",
    "Accept-Language": "en-US,en;q=0.9,zh-TW;q=0.8,zh;q=0.7,zh-CN;q=0.6",
}
_CAPTCHA_ID_RE = re.compile(r"[?&;]t=([0-9a-f]{32})")


class ImmdError(Exception):
    """A call to ImmD failed. step = which call, for the message shown to staff."""

    def __init__(self, step: str, message: str, status: int | None = None):
        super().__init__(f"{step}: {message}")
        self.step = step
        self.message = message
        self.status = status


class ImmdQueueError(ImmdError):
    """The surge-control gate did not hand out a ticket (busy / waiting room)."""


class ImmdClient:
    def __init__(self, ticket_id: str = "", timeout: float = 30, session: requests.Session | None = None,
                 trn: str = "", web_access_token: str = ""):
        self.ticket_id = ticket_id
        self.trn = trn
        self.web_access_token = web_access_token
        self.timeout = timeout
        self.http = session or requests.Session()
        self.http.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json, text/plain, */*"})

    # ---- low level ----

    def _headers(self, page: str = "form1003A", with_ticket: bool = True, app: bool = True) -> dict[str, str]:
        h = {"Origin": WEB, "Referer": CLIENT_PAGE + page}
        if app:
            h.update(_APP_HEADERS)
            if self.web_access_token:
                h["webAccessToken"] = self.web_access_token
        if with_ticket:
            if not self.ticket_id:
                raise ImmdError("ticket", "Chưa có ticket ImmD")
            h["ticketId"] = self.ticket_id
        return h

    def _request(self, step: str, method: str, url: str, *, retries: int = 0, **kwargs) -> requests.Response:
        kwargs.setdefault("timeout", self.timeout)
        last: Exception | None = None
        for attempt in range(retries + 1):
            try:
                res = self.http.request(method, url, **kwargs)
            except (requests.ConnectionError, requests.Timeout) as exc:
                last = exc
                if attempt < retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise ImmdError(step, f"Không kết nối được ImmD ({exc.__class__.__name__})") from exc
            if res.status_code >= 500 and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            if res.status_code >= 400:
                raise ImmdError(step, f"ImmD trả lỗi HTTP {res.status_code}: {res.text[:200]}", res.status_code)
            return res
        raise ImmdError(step, str(last))

    @staticmethod
    def _json(step: str, res: requests.Response) -> Any:
        try:
            return res.json()
        except ValueError as exc:
            raise ImmdError(step, f"ImmD trả dữ liệu không phải JSON: {res.text[:200]}") from exc

    def _post_json(self, step: str, path: str, body: Any, *, raw: bool = False, retries: int = 0,
                   page: str = "form1003A") -> Any:
        data = body if raw else json.dumps(body, ensure_ascii=False)
        res = self._request(step, "POST", API + path, data=data.encode("utf-8"), headers=self._headers(page), retries=retries)
        parsed = self._json(step, res) if res.content else {}
        if isinstance(parsed, dict) and isinstance(parsed.get("webAccessToken"), str) and parsed["webAccessToken"]:
            self.web_access_token = parsed["webAccessToken"]
        return parsed

    # ---- ticket (surge-control gate) ----

    def open_ticket(self) -> str:
        """GET the gate; it answers 307 with the ticket in the Location query string."""
        res = self._request(
            "ticket", "GET", TICKET_URL, allow_redirects=False, retries=1,
            headers={"Referer": "https://www.gov.hk/", "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"},
        )
        location = res.headers.get("Location", "")
        ticket = parse_qs(urlparse(location).query).get("ticketId", [""])[0]
        if res.status_code not in (301, 302, 303, 307, 308) or not ticket:
            raise ImmdQueueError("ticket", f"Cổng ImmD chưa cấp ticket (HTTP {res.status_code}); có thể đang đông, thử lại sau",
                                 res.status_code)
        self.ticket_id = ticket
        return ticket

    def renew_ticket(self) -> dict:
        return self._post_json("renewTicket", "surgeGate//renewTicket", {"ticketId": self.ticket_id}, retries=1)

    def release_ticket(self) -> None:
        if self.ticket_id:
            self._post_json("releaseTicket", "surgeGate//releaseTicket", {"ticketId": self.ticket_id})

    # ---- captcha (typed by staff) ----

    def new_captcha(self) -> str:
        """captchaId of a fresh captcha for this ticket."""
        res = self._request("captcha", "GET", CAPTCHA + "botdetectcaptcha?get=html&c=enCaptcha",
                            headers=self._headers("declaration", app=False), retries=1)
        m = _CAPTCHA_ID_RE.search(res.text)
        if not m:
            raise ImmdError("captcha", "Không đọc được mã captcha trong trang ImmD")
        return m.group(1)

    def captcha_image(self, captcha_id: str, reload: bool = False) -> bytes:
        """JPEG of the captcha. reload=True draws a new code for the same captchaId (as the reload button)."""
        url = CAPTCHA + f"botdetectcaptcha?get=image&c=enCaptcha&t={captcha_id}"
        if reload:
            url += f"&d={int(time.time() * 1000)}"
        res = self._request("captchaImage", "GET", url, retries=1,
                            headers={"Referer": CLIENT_PAGE + "declaration", "Accept": "image/*,*/*;q=0.8"})
        if not res.content or not res.headers.get("Content-Type", "image").startswith("image"):
            raise ImmdError("captchaImage", "ImmD không trả ảnh captcha")
        return res.content

    def validate_captcha(self, captcha_id: str, code: str) -> bool:
        body = {"captchaCode": (code or "").strip().upper(), "captchaId": captcha_id}
        res = self._request("captchaValidate", "POST", CAPTCHA + "captchaValidate",
                            data=json.dumps(body), headers=self._headers("declaration"))
        return bool(self._json("captchaValidate", res).get("success"))

    # ---- application numbers ----

    def new_trn(self, captcha_id: str, captcha_code: str) -> tuple[str, str] | None:
        """Get (trn, altTrn) after captcha. ImmD now validates captcha in getSecureTrnEx."""
        secure = self._post_json("getSecureTrn", f"common/getSecureTrnEx?appId={APP_ID}", {
            "captchaCode": (captcha_code or "").strip().upper(), "captchaId": captcha_id,
        }, retries=1, page="declaration")
        raw_result = str((secure or {}).get("result", "")) if isinstance(secure, dict) else ""
        trn = raw_result[:16]
        # A rejected captcha has no TRN; let the session refresh the image and retry.
        if not (trn.isdigit() and len(trn) == 16):
            return None
        self.trn = trn
        self.web_access_token = raw_result[16:]
        alt = self._json("getTrnNew", self._request(
            "getTrnNew", "GET", API + f"common/getTrnNew?appId={APP_ID}", headers=self._headers(), retries=1))
        alt_trn = str(alt.get("result", ""))
        if not alt_trn.isdigit():
            raise ImmdError("getSecureTrn", "ImmD không cấp số hồ sơ (captcha chưa qua hoặc ticket hết hạn?)")
        return trn, alt_trn

    # ---- saved application (Save and Exit -> Retrieve), docs/hk_spec.md 6.7 ----

    def search_saved_app(self, ref_no: str, dob: str, *, trn: str = "", token: str = "") -> str:
        """trn of a saved, not yet submitted application. ref_no = Temporary Application Reference Number,
        dob = applicant's date of birth DD/MM/YYYY. Needs a ticket that passed the captcha."""
        day, month, year = dob.split("/")
        session_trn = trn or self.trn
        access_token = token or self.web_access_token
        body = {
            "token": access_token,
            "visasAppInfoVO": {
                "lang": "", "dobDay": day, "dobMonth": month, "dobYear": year, "flowType": "2VT", "previousArn": "",
                "tdExpDay": "", "tdExpMonth": "", "tdExpYear": "", "option1": "", "option2": "", "option3": "",
                "option4": "", "option5": "", "extraInfo": "", "altTrn": "", "companyKey": "", "needPassword": False,
                "newReference": False, "inputInfo": False, "readyToSave": False, "emailDifferent": False,
                "emailInvalid": False, "saveCompleted": False, "saveError": False, "savedExpDate": None,
                "saveVer": 2, "refNo": ref_no, "trn": session_trn,
            },
        }
        try:
            result = self._post_json("searchSavedAppInfo", "pnv/common/searchSavedAppInfoWithValidation",
                                     body, page="declaration")
        except ImmdError as exc:
            if exc.status == 400:
                raise ImmdError("searchSavedAppInfo", f"ImmD không tìm thấy đơn {ref_no}: sai ref_no / ngày sinh, "
                                "hoặc đơn đã nộp / hết hạn lưu", 400) from exc
            raise
        saved_trn = str((result or {}).get("trn", ""))
        if not (saved_trn.isdigit() and len(saved_trn) == 16):
            raise ImmdError("searchSavedAppInfo", f"ImmD không trả số hồ sơ của đơn {ref_no}")
        self.trn = saved_trn
        return saved_trn

    def retrieve_app(self, trn: str, dob_yyyymmdd: str) -> dict:
        """The saved application: applicationInfo (refNo, altTrn, saveCnt…) + form1003A (ern, suppDocList…)."""
        body = {"depDobDay": "", "depDobMonth": "", "depDobYear": "", "depPob": "", "depDeclaredCnt": 0,
                "companyKey": "", "engGivenName": "", "applicationCount": 0, "trn": trn, "dob": dob_yyyymmdd}
        result = self._post_json("retrieveApp", "pnv/visit/retrieveApp", body, page="startFlow")
        if not (isinstance(result, dict) and isinstance(result.get("form1003A"), dict)
                and result.get("applicationInfo", {}).get("refNo")):
            raise ImmdError("retrieveApp", "ImmD không trả nội dung đơn đã lưu")
        return result

    # ---- supporting documents ----

    def upload_file(self, trn: str, alt_trn: str, *, filename: str, data: bytes, file_type: str,
                    slot_id: int, max_files: int = 5) -> dict:
        """Upload one file; returns the suppDocList entry for the form."""
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "pdf": "application/pdf",
                "gif": "image/gif", "tif": "image/tiff", "tiff": "image/tiff"}.get(ext)
        if not mime:
            raise ImmdError("upload", f"Định dạng file không nhận: {filename}")
        body = {"files": [{
            "base64value": base64.b64encode(data).decode("ascii"),
            "filename": f"APP1#{filename}", "filemime": {"ext": ext, "mime": mime},
            "filesize": len(data), "fileType": file_type, "id": slot_id, "maxFiles": max_files,
            "ern": "", "rawFilename": filename,
        }]}
        result = self._post_json("upload", f"common/uploadGetThumbTrn?trn={trn}&dependent_trn={alt_trn}", body)
        parts = result.get("result") if isinstance(result, dict) else None
        if not (isinstance(parts, list) and len(parts) >= 2 and str(parts[0]).startswith(file_type + "#")):
            raise ImmdError("upload", f"ImmD không nhận file {filename}")
        return {"fullFilename": parts[0], "filename": filename, "thumb": parts[1],
                "filesize": len(data), "docType": file_type}

    def delete_file(self, trn: str, alt_trn: str, full_filename: str) -> None:
        self._post_json("deleteFile", f"common/deleteFileWithTrn?principle_trn={trn}&type=&dependent_trn={alt_trn}",
                        full_filename, raw=True)

    # ---- form ----

    def draw_form_a(self, body: dict) -> dict:
        return self._post_json("drawFormA", "pnv/visit/drawFormA?lang=", body)

    def signing_form_a(self, body: dict) -> dict:
        result = self._post_json("signingFormA", "pnv/visit/signingFormA", body)
        if not (isinstance(result, dict) and result.get("form1003A", {}).get("ern")):
            raise ImmdError("signingFormA", "ImmD không trả mã đơn (ern) sau khi ký")
        return result

    def save_case(self, body: dict) -> dict:
        result = self._post_json("saveCase", "pnv/visit/saveCase?lang=en-US", body)
        if not (isinstance(result, dict) and result.get("refNo")):
            raise ImmdError("saveCase", "ImmD không trả số tham chiếu (refNo)")
        return result
