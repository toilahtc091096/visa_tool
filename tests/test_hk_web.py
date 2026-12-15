import os
import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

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
        for x in (mock.patch.object(hk_run.itinerary, "render_pdf", return_value=b"%PDF-1.4 x"),
                  mock.patch.object(hk_run.hk_application, "add_application"),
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
