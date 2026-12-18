import os
import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

from tests.test_hk_run import _one_page_pdf
from tests.test_hk_session import Clock, FakeClient


class HkWebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.modules.setdefault("weasyprint", types.SimpleNamespace(HTML=object))
        from fastapi.testclient import TestClient
        import server
        from hk import session as hs
        from hk import web_routes
        cls.server, cls.hs, cls.routes = server, hs, web_routes
        cls.client = TestClient(server.app)

    def setUp(self):
        users = {"user-key": {"id": 1, "username": "bao", "staff_code": "BAO"},
                 "long-key": {"id": 2, "username": "long", "staff_code": "LONG"}}
        self.store = self.hs.HkSessionStore(client_factory=FakeClient, clock=Clock())
        p = [
            mock.patch.dict(os.environ, {"ACCESS_GUARD": "enforce", "VISA_API_KEY": "shared"}),
            mock.patch.object(self.routes, "get_web_user_by_api_key", side_effect=lambda k: users.get(k)),
            mock.patch.object(self.hs, "store", self.store),
            mock.patch.object(self.hs, "log_event"),
            mock.patch.object(self.store, "_ensure_keeper"),
        ]
        for x in p:
            x.start()
            self.addCleanup(x.stop)

    def post(self, path, body=None, key="user-key"):
        return self.client.post(path, json=body or {}, headers={"X-Api-Key": key})

    def test_page_is_public_and_assets_load(self):
        r = self.client.get("/web/hk")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Visa Hồng Kông", r.text)
        page = (Path(self.server.__file__).resolve().parent / "web" / "hk.html").read_text(encoding="utf-8")
        for ref in re.findall(r'(?:src|href)="/web/((?:js|css)/[^"]+)"', page):
            self.assertEqual(self.client.get("/web/" + ref).status_code, 200, ref)

    def test_preview_with_user_key_is_always_a_dry_run(self):
        import json
        from hk import run as hk_run
        tmp = Path(self.server.__file__).resolve().parent / "resources" / "hongkong" / "mock_case" / "run_hk_local_dry.json"
        body = json.loads(tmp.read_text(encoding="utf-8"))
        import tempfile
        out = tempfile.TemporaryDirectory()
        self.addCleanup(out.cleanup)
        for x in (mock.patch.object(hk_run.itinerary, "render_pdf", return_value=_one_page_pdf()),
                  mock.patch.object(hk_run.hk_application, "finish_run"),
                  mock.patch.object(hk_run.address, "find_hotel", return_value=None),
                  mock.patch.object(hk_run, "OUTPUT_ROOT", Path(out.name))):
            x.start()
            self.addCleanup(x.stop)
        self.assertEqual(self.post("/web/hk/preview", body, key="shared").status_code, 401)
        r = self.post("/web/hk/preview", {**body, "dry_run": False})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["dry_run"])
        self.assertTrue(r.json()["preview"])
        pdf = self.client.get("/web/hk/itinerary/C0000000", headers={"X-Api-Key": "user-key"})
        self.assertEqual((pdf.status_code, pdf.headers["content-type"]), (200, "application/pdf"))
        self.assertEqual(self.client.get("/web/hk/itinerary/X1", headers={"X-Api-Key": "user-key"}).status_code, 404)
        sid = self.post("/web/hk/session/start", key="long-key").json()["session_id"]
        self.assertEqual(self.post("/web/hk/preview", {**body, "session_id": sid}).status_code, 404)   # not his session

    def test_run_from_page_is_real_with_users_own_session(self):
        import json
        from hk import run as hk_run
        tmp = Path(self.server.__file__).resolve().parent / "resources" / "hongkong" / "mock_case" / "run_hk_local_dry.json"
        body = json.loads(tmp.read_text(encoding="utf-8"))
        with mock.patch.object(hk_run, "run", return_value={"dry_run": False, "ref_no": "100000001"}) as run, \
                mock.patch.object(self.routes, "log_event"):
            self.assertEqual(self.post("/web/hk/run", body, key="shared").status_code, 401)
            r = self.post("/web/hk/run", {**body, "dry_run": True})
            self.assertEqual(r.status_code, 400)                                  # no session
            self.assertIn("session_id", r.json()["detail"]["error"])
            other = self.post("/web/hk/session/start", key="long-key").json()["session_id"]
            self.assertEqual(self.post("/web/hk/run", {**body, "session_id": other}).status_code, 404)
            run.assert_not_called()
            mine = self.post("/web/hk/session/start").json()["session_id"]
            r = self.post("/web/hk/run", {**body, "session_id": mine, "dry_run": True})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()["ref_no"], "100000001")
            req = run.call_args.args[0]
            self.assertEqual((req.dry_run, req.session_id), (False, mine))
            run.side_effect = hk_run.RunHkError("ImmD lỗi ở bước upload: x", 502, step="upload")
            r = self.post("/web/hk/run", {**body, "session_id": mine})
            self.assertEqual((r.status_code, r.json()["detail"]["step"]), (502, "upload"))

    def test_immd_link_redirects_to_ticket_gate_uncached(self):
        r = self.client.get("/web/hk/immd", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertIn("surgecontrolgate/ticket/getTicketGet", r.headers["location"])
        self.assertEqual(r.headers["cache-control"], "no-store")

    def test_endpoints_need_user_key(self):
        self.assertEqual(self.client.get("/web/hk/sessions").status_code, 401)
        self.assertEqual(self.post("/web/hk/session/start", key="shared").status_code, 401)

    def test_start_captcha_ready_close(self):
        d = self.post("/web/hk/session/start").json()
        self.assertTrue(d["ok"])
        sid = d["session_id"]
        self.assertTrue(d["captcha_image"].startswith("data:image/jpeg"))

        wrong = self.post(f"/web/hk/session/{sid}/captcha", {"code": "nope"})
        self.assertEqual(wrong.status_code, 200)
        self.assertFalse(wrong.json()["ok"])
        self.assertIn("captcha_image", wrong.json())

        ok = self.post(f"/web/hk/session/{sid}/captcha", {"code": "AB12"}).json()
        self.assertEqual((ok["ok"], ok["state"], ok["trn"]), (True, "ready", "1" * 16))

        lst = self.client.get("/web/hk/sessions", headers={"X-Api-Key": "user-key"}).json()
        self.assertEqual((lst["user"], len(lst["sessions"])), ("bao", 1))
        self.assertEqual(self.client.get(f"/web/hk/session/{sid}", headers={"X-Api-Key": "long-key"}).status_code, 404)

        self.assertTrue(self.post(f"/web/hk/session/{sid}/close").json()["ok"])
        self.assertEqual(self.client.get(f"/web/hk/session/{sid}", headers={"X-Api-Key": "user-key"}).status_code, 404)

    def _apps_db(self):
        from datetime import date, timedelta
        from hk import web_routes as wr
        today = date.today()
        rows = {
            1: {"id": 1, "created_by": "bao", "full_name": "NGUYEN VAN A", "passport_no": "C0000001", "ref_no": "100000001",
                "dob": "01/02/1990", "save_expired_at": (today + timedelta(days=2)).strftime("%Y%m%d"), "status": "saved",
                "error": "", "created_at": "2026-12-01T10:00:00+07:00"},
            2: {"id": 2, "created_by": "long", "full_name": "TRAN THI B", "passport_no": "C0000002", "ref_no": "100000002",
                "dob": "03/04/1985", "save_expired_at": "", "status": "saved", "error": "",
                "created_at": (today - timedelta(days=4)).isoformat() + "T09:00:00+07:00"},
            3: {"id": 3, "created_by": "bao", "full_name": "LE C", "passport_no": "C0000003", "ref_no": "", "dob": "05/06/1970",
                "save_expired_at": "", "status": "error", "error": "upload: 500", "created_at": "2026-12-02T10:00:00+07:00"},
            4: {"id": 4, "created_by": "bao", "full_name": "PHAM D", "passport_no": "C0000004", "ref_no": "", "dob": "07/08/1995",
                "save_expired_at": "", "status": "draft", "error": "", "created_at": "2026-12-15T10:00:00+07:00"},
        }
        calls = []

        def update(app_id, changes):
            calls.append((app_id, changes))
            rows[app_id] = {**rows[app_id], **changes}
            return dict(rows[app_id])

        for x in (mock.patch.object(wr.hk_application, "list_applications", side_effect=lambda q="": [dict(r) for r in rows.values()]),
                  mock.patch.object(wr.hk_application, "get_application", side_effect=lambda i: dict(rows[i]) if i in rows else None),
                  mock.patch.object(wr.hk_application, "update_application", side_effect=update),
                  mock.patch.object(wr, "log_event")):
            x.start()
            self.addCleanup(x.stop)
        return today, calls

    def test_applications_list_with_days_left(self):
        from datetime import timedelta
        today, _ = self._apps_db()
        self.assertEqual(self.client.get("/web/hk/applications").status_code, 401)
        d = self.client.get("/web/hk/applications", headers={"X-Api-Key": "long-key"}).json()
        by_id = {r["id"]: r for r in d["applications"]}
        self.assertEqual(len(by_id), 4)                                   # everyone sees all rows
        self.assertEqual((by_id[4]["dob"], by_id[4]["days_left"]), ("07/08/1995", None))   # draft: DOB already there
        self.assertEqual((by_id[1]["days_left"], by_id[1]["expiry_estimated"]), (2, False))
        self.assertEqual(by_id[1]["expires_on"], (today + timedelta(days=2)).isoformat())
        self.assertEqual((by_id[2]["days_left"], by_id[2]["expiry_estimated"]), (10, True))   # created 4 days ago + 14
        self.assertIsNone(by_id[3]["days_left"])                          # error, no ref_no

    def test_application_update_ref_status_and_owner(self):
        from datetime import timedelta
        today, calls = self._apps_db()
        self.assertEqual(self.post("/web/hk/applications/1", {"status": "submitted"}, key="long-key").status_code, 403)
        self.assertEqual(self.post("/web/hk/applications/9", {"status": "submitted"}).status_code, 404)
        self.assertEqual(self.post("/web/hk/applications/1", {"ref_no": "12 34"}).status_code, 400)
        self.assertEqual(self.post("/web/hk/applications/1", {}).status_code, 400)

        r = self.post("/web/hk/applications/1", {"ref_no": "100000009"}).json()
        self.assertEqual(calls[-1], (1, {"ref_no": "100000009",
                                         "save_expired_at": (today + timedelta(days=14)).strftime("%Y%m%d")}))
        self.assertEqual((r["application"]["ref_no"], r["application"]["days_left"]), ("100000009", 14))

        self.post("/web/hk/applications/1", {"save_expired_at": "31/12/2026"})
        self.assertEqual(calls[-1], (1, {"save_expired_at": "20261231"}))
        self.assertEqual(self.post("/web/hk/applications/1", {"save_expired_at": "mai"}).status_code, 400)

        self.assertEqual(self.post("/web/hk/applications/1", {"status": "submitted"}).json()["application"]["status"], "submitted")

        # draft row: typing the code saved by hand on ImmD makes it "saved"
        self.assertEqual(self.post("/web/hk/applications/4", {"ref_no": "100000044"}).json()["application"]["status"], "saved")

    def test_edit_body_from_last_run(self):
        self._apps_db()
        import hk.web_routes as wr
        case = {"applicant": {"surname": "NGUYEN"}}
        with mock.patch.object(wr.hk_application, "get_application",
                               side_effect=lambda i: {1: {"id": 1, "ref_no": "100000001",
                                                          "payload_json": {"case": case, "r2_folder": "hk_jobs/j1", "local_folder": ""}},
                                                      3: {"id": 3, "ref_no": "", "payload_json": {"case": case}}}.get(i)):
            r = self.client.get("/web/hk/applications/1/edit-body", headers={"X-Api-Key": "user-key"})
            self.assertEqual(r.status_code, 200, r.text)
            body = r.json()["body"]
            self.assertEqual((body["edit"], body["dry_run"], body["r2_folder"], body["case"]),
                             ({"ref_no": "100000001"}, True, "hk_jobs/j1", case))
            self.assertNotIn("local_folder", body)
            self.assertEqual(self.client.get("/web/hk/applications/3/edit-body", headers={"X-Api-Key": "user-key"}).status_code, 400)
            self.assertEqual(self.client.get("/web/hk/applications/9/edit-body", headers={"X-Api-Key": "user-key"}).status_code, 404)
            self.assertEqual(self.client.get("/web/hk/applications/1/edit-body").status_code, 401)

    def test_update_application_rejects_unknown_status(self):
        from database.crud import hk_application
        with mock.patch.object(hk_application, "get_connection") as conn:
            with self.assertRaises(ValueError):
                hk_application.update_application(1, {"status": "deleted"})
            conn.assert_not_called()

    def test_hk_script_is_valid_js(self):
        import shutil
        import subprocess
        import tempfile

        if not shutil.which("node"):
            self.skipTest("node is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            f = os.path.join(tmp, "hk.js")
            Path(f).write_text(self.server.web_asset_text("js/hk.js"), encoding="utf-8")
            proc = subprocess.run(["node", "--check", f], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
