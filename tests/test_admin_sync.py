"""ADMIN sync buttons: /sync/start + /sync/status on a house, /web/admin/sync on the web."""
import sys
import threading
import types
import unittest
from unittest import mock

sys.modules.setdefault("weasyprint", types.SimpleNamespace(HTML=object))

FAKE_RESULT = {
    "ok": True, "total": 4, "matched": 3, "updated": 2, "skipped": 1, "display_only": 0,
    "items": [{"ok": True}, {"ok": False, "reason": "missing_first_applyid"}],
}


class SyncEndpointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        import server
        cls.server = server
        cls.client = TestClient(server.app)

    def setUp(self):
        # the local .env may enforce the access guard: the test client is not 127.0.0.1
        env = mock.patch.dict("os.environ", {"ACCESS_GUARD": "off"})
        env.start()
        self.addCleanup(env.stop)
        self.server._sync_after_run_state.update(running=False, pending=False, source="", started_at="", last=None)

    def _local(self, yes=True):
        return mock.patch.object(self.server, "_is_local_request", return_value=yes)

    def _enabled(self, yes=True):
        return mock.patch.object(self.server, "_is_sync_draft_enabled", return_value=yes)

    def test_local_only(self):
        with self._local(False):
            self.assertEqual(self.client.get("/sync/status").status_code, 403)
            self.assertEqual(self.client.post("/sync/start").status_code, 403)

    def test_disabled_house_says_so(self):
        with self._local(), self._enabled(False):
            r = self.client.post("/sync/start")
        self.assertEqual(r.status_code, 400)
        self.assertIn("SYNC_DRAFT_ENABLED", r.json()["detail"]["error"])

    def test_start_runs_and_keeps_last_result(self):
        done = threading.Event()

        async def fake_sync(**kwargs):
            return FAKE_RESULT

        real_record = self.server._record_sync

        def record(summary):
            real_record(summary)
            done.set()

        with self._local(), self._enabled(), \
             mock.patch.object(self.server, "sync_draft_visa_registrations", side_effect=fake_sync), \
             mock.patch.object(self.server, "_record_sync", side_effect=record):
            r = self.client.post("/sync/start").json()
            self.assertTrue(r["started"])
            self.assertTrue(done.wait(5))
            for _ in range(50):  # the worker clears "running" right after recording
                if not self.server._sync_after_run_state["running"]:
                    break
                threading.Event().wait(0.02)
            s = self.client.get("/sync/status").json()
        self.assertFalse(s["running"])
        last = s["last"]
        self.assertEqual((last["source"], last["ok"], last["updated"], last["total"]), ("admin", True, 2, 4))
        self.assertEqual(last["skip_reasons"], {"missing_first_applyid": 1})

    def test_second_press_while_running_is_queued(self):
        self.server._sync_after_run_state.update(running=True, source="scheduler")
        with self._local(), self._enabled():
            r = self.client.post("/sync/start").json()
        self.assertEqual((r["started"], r["queued"]), (False, True))
        self.assertTrue(self.server._sync_after_run_state["pending"])
        self.server._sync_after_run_state.update(running=False, pending=False)

    def test_failed_sync_is_shown(self):
        s = self.server._sync_summary(None, "admin", "2026-01-01 00:00:00", 1.0, error="RuntimeError: boom")
        self.assertFalse(s["ok"])
        self.assertEqual(s["error"], "RuntimeError: boom")

    def test_web_admin_sync_asks_every_house(self):
        with mock.patch.object(self.server, "_web_user", return_value={"staff_code": "ADMIN"}), \
             mock.patch.object(self.server.web_portal, "sync_status", side_effect=lambda h: {"ok": True, "running": h == "TAI"}):
            d = self.client.get("/web/admin/sync").json()
        self.assertEqual([h["house"] for h in d["houses"]], list(self.server.WEB_HOUSES))
        self.assertTrue(next(h for h in d["houses"] if h["house"] == "TAI")["running"])

    def test_admin_status_counts_deletable_not_found(self):
        state = {"ok": True, "running": False, "last": {"matched": 5, "not_found_ids": [3, 4, 5]}}
        with mock.patch.object(self.server, "_web_user", return_value={"staff_code": "ADMIN"}), \
             mock.patch.object(self.server.admin_report, "ids_in_other_house", return_value={4}) as other, \
             mock.patch.object(self.server.web_portal, "sync_status", return_value=state):
            d = self.client.get("/web/admin/sync").json()
        self.assertEqual(d["houses"][0]["last"]["not_found_deletable"], 1)
        other.assert_any_call([3, 4, 5], d["houses"][0]["house"])
        # DB down: the status still answers, without the count
        with mock.patch.object(self.server, "_web_user", return_value={"staff_code": "ADMIN"}), \
             mock.patch.object(self.server.admin_report, "ids_in_other_house", side_effect=RuntimeError("db")), \
             mock.patch.object(self.server.web_portal, "sync_status", return_value=state):
            d = self.client.get("/web/admin/sync").json()
        self.assertNotIn("not_found_deletable", d["houses"][0]["last"])

    def test_web_admin_sync_start_and_bad_house(self):
        with mock.patch.object(self.server, "_web_user", return_value={"staff_code": "ADMIN"}), \
             mock.patch.object(self.server.web_portal, "sync_start", return_value={"ok": True, "started": True}) as start:
            d = self.client.post("/web/admin/sync/phong").json()
        start.assert_called_once_with("PHONG")
        self.assertEqual((d["house"], d["started"]), ("PHONG", True))
        with mock.patch.object(self.server, "_web_user", return_value={"staff_code": "ADMIN"}):
            r = self.client.post("/web/admin/sync/NOPE")
        self.assertEqual(r.status_code, 400)

    def test_staff_sees_only_own_records_in_the_sync(self):
        state = {"ok": True, "enabled": True, "running": False, "last": {
            "ok": True, "source": "admin", "finished_at": "x", "seconds": 1, "error": "", "total": 900, "matched": 3,
            "skip_reasons": {"api need new token": 2}, "not_found_ids": [3, 4],
            "matched_items": [{"id": 1, "full_name": "MINE"}, {"id": 2, "full_name": "OTHER"}, {"id": ""}]}}
        with mock.patch.object(self.server, "_web_user", return_value={"staff_code": "bao"}), \
             mock.patch.object(self.server.admin_report, "own_record_ids", return_value={1, 3}) as own, \
             mock.patch.object(self.server.web_portal, "sync_status", return_value=state):
            r = self.client.get("/web/admin/sync")
        own.assert_called_once_with([1, 2, 3, 4], "BAO")
        last = r.json()["houses"][0]["last"]
        self.assertEqual([m["id"] for m in last["matched_items"]], [1])
        self.assertEqual((last["not_found"], last["token_expired"]), (1, False))
        for hidden in ("total", "matched", "skip_reasons", "not_found_ids"):
            self.assertNotIn(hidden, last)
        self.assertNotIn("OTHER", r.text)

    def test_staff_can_start_the_sync(self):
        answer = {"ok": True, "started": True, "queued": False, "last": {"matched_items": [{"full_name": "OTHER"}]}}
        with mock.patch.object(self.server, "_web_user", return_value={"staff_code": "BAO"}), \
             mock.patch.object(self.server.web_portal, "sync_start", return_value=answer) as start:
            r = self.client.post("/web/admin/sync/hai")
        start.assert_called_once_with("HAI")
        self.assertEqual(r.json(), {"house": "HAI", "ok": True, "started": True, "queued": False})


class NotFoundRecordsTest(unittest.TestCase):
    """Records the sync of a house did not find ("api need new token" = wrong house): list + delete."""

    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        import server
        cls.server = server
        cls.client = TestClient(server.app)

    def setUp(self):
        for p in (mock.patch.dict("os.environ", {"ACCESS_GUARD": "off"}),
                  mock.patch.object(self.server, "_web_admin", return_value={"username": "admin", "staff_code": "ADMIN"})):
            p.start()
            self.addCleanup(p.stop)

    def _status(self, **last):
        base = {"finished_at": "2026-12-01 10:40:57", "matched": 79, "not_found_ids": [11, 12]}
        return mock.patch.object(self.server.web_portal, "sync_status",
                                 return_value={"ok": True, "running": False, "last": {**base, **last}})

    def test_summary_keeps_not_found_ids(self):
        result = {"items": [{"ok": False, "id": 5, "reason": "api need new token"},
                            {"ok": False, "id": 6, "reason": "missing_first_applyid"}, {"ok": True, "id": 7}]}
        s = self.server._sync_summary(result, "admin", "", 1.0)
        self.assertEqual(s["not_found_ids"], [5])

    def test_summary_keeps_matched_before_after(self):
        result = {"items": [
            {"ok": True, "id": 1, "full_name": "A", "passport_number": "E1", "visa_type": "L30",
             "previous_status": "submitted", "internal_status": "submitted", "remote_status": "已提交"},
            {"ok": True, "id": 2, "full_name": "B", "passport_number": "E2", "visa_type": "M",
             "previous_status": "submitted", "internal_status": "needs_fix", "remote_status": "驳回待修改"},
            {"ok": False, "id": 3, "reason": "api need new token"},
            # approved records are not asked to the API: not "matched"
            {"ok": True, "id": 4, "reason": "display_only_no_api_sync", "internal_status": "approved", "remote_status": ""},
        ]}
        s = self.server._sync_summary(result, "admin", "", 1.0)
        self.assertEqual([m["id"] for m in s["matched_items"]], [2])  # only changed
        self.assertEqual((s["matched_items"][0]["before"], s["matched_items"][0]["after"]), ("submitted", "needs_fix"))
        self.assertEqual(s["skip_reasons"], {"api need new token": 1})

    def test_list_uses_last_sync_ids(self):
        with self._status(), mock.patch.object(self.server.admin_report, "list_records_by_ids",
                                               return_value=[{"id": 11}]) as lst:
            d = self.client.get("/web/admin/sync/hai/not-found").json()
        lst.assert_called_once_with([11, 12], "HAI")
        self.assertEqual(d["items"], [{"id": 11}])

    def test_refuses_when_nothing_matched(self):
        # every record "not found" = the token expired, not wrong records
        with self._status(matched=0):
            r = self.client.get("/web/admin/sync/HAI/not-found")
        self.assertEqual(r.status_code, 400)
        self.assertIn("token", r.json()["detail"]["error"])

    def test_delete_only_ids_of_last_sync_and_backs_up(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp, self._status(), \
             mock.patch.object(self.server, "_DELETED_DIR", Path(tmp)), \
             mock.patch.object(self.server.admin_report, "delete_records_by_ids",
                               return_value=[{"id": 11, "passport_number": "E1"}]) as dele:
            d = self.client.post("/web/admin/sync/HAI/not-found/delete", json={"ids": [11, 99]}).json()
            dele.assert_called_once_with([11], "HAI")
            self.assertEqual(d["deleted"], 1)
            self.assertIn('"E1"', (Path(tmp) / d["backup"]).read_text(encoding="utf-8"))
        with self._status():
            r = self.client.post("/web/admin/sync/HAI/not-found/delete", json={"ids": [99]})
        self.assertEqual(r.status_code, 400)

    def test_delete_refused_when_not_in_another_house(self):
        # the DB deletes nothing when the passport has no record in another house
        with self._status(), \
             mock.patch.object(self.server.admin_report, "delete_records_by_ids", return_value=[]):
            r = self.client.post("/web/admin/sync/HAI/not-found/delete", json={"ids": [11]})
        self.assertEqual(r.status_code, 400)
        self.assertIn("nhà khác", r.json()["detail"]["error"])


class WebPortalSyncTest(unittest.TestCase):
    def test_status_never_raises(self):
        import services.web_portal as wp
        with mock.patch.object(wp.requests, "get", side_effect=wp.requests.ConnectionError("down")):
            s = wp.sync_status("HAI")
        self.assertFalse(s["ok"])
        self.assertIn("HAI", s["error"])

    def test_start_calls_house_port(self):
        import services.web_portal as wp
        resp = mock.Mock(status_code=200, json=lambda: {"ok": True, "started": True})
        with mock.patch.object(wp.requests, "post", return_value=resp) as post:
            self.assertTrue(wp.sync_start("TAI")["started"])
        self.assertEqual(post.call_args.args[0], "http://127.0.0.1:30000/sync/start")


if __name__ == "__main__":
    unittest.main()
