import json
import unittest

import requests

from hk.immd_client import ImmdClient, ImmdError, ImmdQueueError

TICKET = "838-11111111-2222-3333-4444-555555555555"
CAPTCHA_ID = "0123456789abcdef0123456789abcdef"


def response(status=200, body=b"", headers=None):
    r = requests.Response()
    r.status_code = status
    r._content = body if isinstance(body, bytes) else json.dumps(body).encode()
    r.headers.update(headers or {})
    return r


class FakeHttp:
    """Answers by URL fragment; records every call."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []
        self.headers = {}

    def request(self, method, url, **kw):
        self.calls.append((method, url, kw))
        for fragment, answer in self.routes.items():
            if fragment in url:
                return answer(method, url, kw) if callable(answer) else answer
        raise AssertionError(f"unexpected call {method} {url}")


class TicketTest(unittest.TestCase):
    def test_ticket_from_redirect_location(self):
        loc = f"https://webapp.es2.immd.gov.hk/applies2-client/visa-app-duet/en-US?svcId=838&appType=VT&ticketId={TICKET}"
        http = FakeHttp({"getTicketGet": response(307, b"", {"Location": loc})})
        c = ImmdClient(session=http)
        self.assertEqual(c.open_ticket(), TICKET)
        self.assertEqual(c.ticket_id, TICKET)
        method, url, kw = http.calls[0]
        self.assertFalse(kw["allow_redirects"])
        self.assertEqual(kw["headers"]["Referer"], "https://www.gov.hk/")

    def test_no_redirect_is_queue_error(self):
        http = FakeHttp({"getTicketGet": response(200, b"<html>waiting room</html>")})
        with self.assertRaises(ImmdQueueError):
            ImmdClient(session=http).open_ticket()

    def test_api_calls_need_ticket_and_send_it(self):
        http = FakeHttp({"renewTicket": response(200, {"ticketExpireDate": "x"})})
        with self.assertRaises(ImmdError):
            ImmdClient(session=http).renew_ticket()
        c = ImmdClient(ticket_id=TICKET, session=http)
        c.renew_ticket()
        _, url, kw = http.calls[-1]
        self.assertIn("surgeGate//renewTicket", url)
        self.assertEqual(kw["headers"]["ticketId"], TICKET)
        self.assertEqual(json.loads(kw["data"]), {"ticketId": TICKET})


class CaptchaTest(unittest.TestCase):
    def test_captcha_id_image_and_validate(self):
        html = (f'<img id="enCaptcha_CaptchaImage" src="/common-services/captcha_4_0_beta_3_5/botdetectcaptcha'
                f'?get=image&amp;c=enCaptcha&amp;t={CAPTCHA_ID}" />').encode()
        http = FakeHttp({
            "get=html": response(200, html),
            "get=image": response(200, b"\xff\xd8jpeg", {"Content-Type": "image/jpeg"}),
            "captchaValidate": lambda m, u, kw: response(200, {"success": json.loads(kw["data"])["captchaCode"] == "AB12"}),
        })
        c = ImmdClient(ticket_id=TICKET, session=http)
        self.assertEqual(c.new_captcha(), CAPTCHA_ID)
        self.assertEqual(c.captcha_image(CAPTCHA_ID), b"\xff\xd8jpeg")
        c.captcha_image(CAPTCHA_ID, reload=True)
        self.assertIn("&d=", http.calls[-1][1])
        self.assertTrue(c.validate_captcha(CAPTCHA_ID, " ab12 "))     # upper-cased, trimmed
        self.assertFalse(c.validate_captcha(CAPTCHA_ID, "zzzz"))

    def test_missing_captcha_id(self):
        http = FakeHttp({"get=html": response(200, b"<div>nothing</div>")})
        with self.assertRaises(ImmdError):
            ImmdClient(ticket_id=TICKET, session=http).new_captcha()


class TrnTest(unittest.TestCase):
    def test_trn_uses_captcha_bound_secure_endpoint(self):
        http = FakeHttp({
            "getSecureTrnEx": response(200, {"result": "8380000000000001FAKEtokenFAKEtoken=="}),
            "getTrnNew": response(200, {"result": "8380000000000002"}),
        })
        client = ImmdClient(ticket_id=TICKET, session=http)
        self.assertEqual(client.new_trn(CAPTCHA_ID, " ab12 "),
                         ("8380000000000001", "8380000000000002"))
        self.assertEqual(client.trn, "8380000000000001")
        self.assertEqual(client.web_access_token, "FAKEtokenFAKEtoken==")
        method, url, kw = http.calls[0]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("common/getSecureTrnEx?appId=838"))
        self.assertEqual(json.loads(kw["data"]), {"captchaCode": "AB12", "captchaId": CAPTCHA_ID})
        self.assertEqual(http.calls[1][2]["headers"]["webAccessToken"], "FAKEtokenFAKEtoken==")

    def test_secure_trn_empty_result_means_captcha_rejected(self):
        http = FakeHttp({"getSecureTrnEx": response(200, {"result": ""})})
        self.assertIsNone(ImmdClient(ticket_id=TICKET, session=http).new_trn(CAPTCHA_ID, "AB12"))


class UploadAndFormTest(unittest.TestCase):
    def test_upload_returns_supp_doc_entry(self):
        def answer(m, u, kw):
            f = json.loads(kw["data"])["files"][0]
            self.assertEqual(f["filename"], "APP1#ve.pdf")
            self.assertEqual(f["filemime"], {"ext": "pdf", "mime": "application/pdf"})
            self.assertEqual((f["fileType"], f["id"], f["maxFiles"], f["filesize"]), ("TRANSPORT_ARRANGE", 7, 5, 3))
            return response(200, {"result": ["TRANSPORT_ARRANGE#1797APP1#ve.pdf", "THUMB"]})
        http = FakeHttp({"uploadGetThumbTrn": answer})
        entry = ImmdClient(ticket_id=TICKET, session=http).upload_file(
            "1" * 16, "2" * 16, filename="ve.pdf", data=b"pdf", file_type="TRANSPORT_ARRANGE", slot_id=7)
        self.assertEqual(entry, {"fullFilename": "TRANSPORT_ARRANGE#1797APP1#ve.pdf", "filename": "ve.pdf",
                                 "thumb": "THUMB", "filesize": 3, "docType": "TRANSPORT_ARRANGE"})
        self.assertIn("trn=1111111111111111&dependent_trn=2222222222222222", http.calls[0][1])

    def test_upload_rejects_unknown_type(self):
        with self.assertRaises(ImmdError):
            ImmdClient(ticket_id=TICKET, session=FakeHttp({})).upload_file(
                "1", "2", filename="a.docx", data=b"x", file_type="OTHER", slot_id=11)

    def test_save_case_needs_ref_no(self):
        http = FakeHttp({"saveCase": response(200, {"refNo": "100000001", "saveExpiredOn": "20261229"})})
        self.assertEqual(ImmdClient(ticket_id=TICKET, session=http).save_case({})["refNo"], "100000001")
        http = FakeHttp({"saveCase": response(200, {"status": 0})})
        with self.assertRaises(ImmdError):
            ImmdClient(ticket_id=TICKET, session=http).save_case({})

    def test_search_saved_app_and_retrieve(self):
        http = FakeHttp({
            "searchSavedAppInfoWithValidation": response(
                200, {"status": 0, "trn": "8380000000000009", "flowType": "2VT4", "webAccessToken": "tok-after-search"}
            ),
            "retrieveApp": response(
                200, {"trn": "8380000000000009", "webAccessToken": "tok-after-retrieve", "form1003A": {"ern": "E"},
                      "applicationInfo": {"refNo": "100000001", "altTrn": "8380000000000010"}}
            ),
        })
        c = ImmdClient(ticket_id=TICKET, session=http, trn="8380000000000001", web_access_token="tok-initial")
        self.assertEqual(c.search_saved_app("100000001", "01/02/1990"), "8380000000000009")
        self.assertTrue(http.calls[0][1].endswith("pnv/common/searchSavedAppInfoWithValidation"))
        self.assertEqual(http.calls[0][2]["headers"]["webAccessToken"], "tok-initial")
        self.assertTrue(http.calls[0][2]["headers"]["Referer"].endswith("/declaration"))
        body = json.loads(http.calls[0][2]["data"])
        self.assertEqual(body["token"], "tok-initial")
        vo = body["visasAppInfoVO"]
        self.assertEqual((vo["dobDay"], vo["dobMonth"], vo["dobYear"], vo["refNo"], vo["flowType"], vo["trn"]),
                         ("01", "02", "1990", "100000001", "2VT", "8380000000000001"))
        self.assertEqual((c.trn, c.web_access_token), ("8380000000000009", "tok-after-search"))

        saved = c.retrieve_app("8380000000000009", "19900201")
        self.assertEqual(saved["applicationInfo"]["refNo"], "100000001")
        self.assertEqual(http.calls[1][2]["headers"]["webAccessToken"], "tok-after-search")
        body = json.loads(http.calls[1][2]["data"])
        self.assertEqual((body["trn"], body["dob"]), ("8380000000000009", "19900201"))
        self.assertEqual(c.web_access_token, "tok-after-retrieve")

    def test_search_saved_app_wrong_dob_is_400(self):
        http = FakeHttp({"searchSavedAppInfoWithValidation": response(400, {"errorMessages": []})})
        with self.assertRaises(ImmdError) as cm:
            ImmdClient(ticket_id=TICKET, session=http).search_saved_app("100000001", "01/02/1990")
        self.assertEqual((cm.exception.step, cm.exception.status), ("searchSavedAppInfo", 400))
        self.assertIn("ngày sinh", cm.exception.message)

    def test_http_error_names_the_step(self):
        http = FakeHttp({"drawFormA": response(400, b"bad")})
        with self.assertRaises(ImmdError) as cm:
            ImmdClient(ticket_id=TICKET, session=http).draw_form_a({})
        self.assertEqual((cm.exception.step, cm.exception.status), ("drawFormA", 400))


if __name__ == "__main__":
    unittest.main()
