import os
import sys
import types
import unittest
from datetime import datetime, timezone
from unittest import mock

from api import r2_archive
from database.crud import web_r2_delete
from services import web_portal as wp
from tests.test_r2_archive import FakeR2


class DeleteFolderTest(unittest.TestCase):
    def setUp(self):
        self.r2 = FakeR2({"L30 - A/1.jpg": 10, "L30 - A/sub/2.pdf": 20, "L30 - AB/x.jpg": 5,
                          "_archive/2026-12-01_100000__E1234567/L30 - A/1.jpg": 1})
        cfg = mock.Mock(bucket_name="visa-data")
        for p in (mock.patch.object(r2_archive, "_build_r2_client", return_value=(self.r2, cfg)),
                  mock.patch.object(r2_archive, "_missing_r2_env_vars", return_value=[])):
            p.start()
            self.addCleanup(p.stop)

    def test_deletes_only_that_folder(self):
        r = r2_archive.api_delete_r2_folder("/L30 - A")
        self.assertEqual((r["ok"], r["prefix"], r["files"], r["bytes"]), (True, "L30 - A/", 2, 30))
        self.assertEqual(sorted(self.r2.objects), ["L30 - AB/x.jpg", "_archive/2026-12-01_100000__E1234567/L30 - A/1.jpg"])

    def test_refuses_missing_archive_and_bad_paths(self):
        self.assertEqual(r2_archive.api_delete_r2_folder("L30 - Z")["error"], "not_found")
        self.assertEqual(r2_archive.api_delete_r2_folder("")["error"], "missing_prefix")
        self.assertEqual(r2_archive.api_delete_r2_folder("_archive/2026-12-01_100000__E1234567")["error"], "invalid_prefix")
        self.assertEqual(r2_archive.api_delete_r2_folder("a/../L30 - A")["error"], "invalid_prefix")
        self.assertEqual(len(self.r2.objects), 4)


class PortalTest(unittest.TestCase):
    def test_passport_typed_or_from_folder_name(self):
        self.assertEqual(wp.delete_passport("L30 - A", " e1234567 "), "E1234567")
        self.assertEqual(wp.delete_passport("e1234567/"), "E1234567")
        self.assertEqual(wp.delete_passport("L30 - A"), "")
        with self.assertRaises(wp.FormError):
            wp.delete_passport("L30 - A", "E1")
        for bad in ("", "_archive/x", "a/../b"):
            with self.assertRaises(wp.FormError, msg=bad):
                wp.delete_passport(bad)

    def test_delete_calls_the_house_instance(self):
        ok = mock.Mock(status_code=200, json=lambda: {"ok": True, "prefix": "A/", "files": 2, "bytes": 5})
        with mock.patch.object(wp.requests, "post", return_value=ok) as post:
            r = wp.delete_folder("phong", "A")
        self.assertEqual((r["ok"], r["house"]), (True, "PHONG"))
        self.assertEqual(post.call_args.args[0], "http://127.0.0.1:20000/r2/folders/delete")
        self.assertEqual(post.call_args.kwargs["json"], {"prefix": "A/"})
        missing = mock.Mock(status_code=404, json=lambda: {"detail": {"ok": False, "error": "not_found"}})
        with mock.patch.object(wp.requests, "post", return_value=missing):
            r = wp.delete_folder("TAI", "A")
        self.assertFalse(r["ok"])
        self.assertIn("không có thư mục A/", r["error"])


class _Cursor:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.conn.log.append((" ".join(sql.split()), params))

    def fetchone(self):
        return self.conn.results.pop(0)

    def fetchall(self):
        return self.conn.results.pop(0)


class _Conn:
    def __init__(self, results=()):
        self.log, self.results = [], list(results)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def cursor(self, **kw):
        return _Cursor(self)

    def close(self):
        pass


class HistoryTest(unittest.TestCase):
    def _run(self, fn, *args, results=()):
        conn = _Conn(results)
        with mock.patch.object(web_r2_delete, "get_connection", return_value=conn):
            return fn(*args), conn.log

    def test_keeps_three_per_passport(self):
        new_id, log = self._run(web_r2_delete.add_delete, {"username": "bao", "staff_code": "bao", "house": "hai",
                                                          "prefix": "A/", "passport_number": "e1234567", "files": 2},
                                results=[{"id": 5}])
        self.assertEqual(new_id, 5)
        self.assertEqual(log[0][1]["passport_number"], "E1234567")
        self.assertEqual((log[0][1]["house"], log[0][1]["staff_code"]), ("HAI", "BAO"))
        self.assertIn("WHERE passport_number = %s ) t WHERE t.rn > %s", log[1][0])
        self.assertEqual(log[1][1], ["E1234567", 3])

    def test_without_passport_kept_per_house_and_folder(self):
        _, log = self._run(web_r2_delete.add_delete, {"username": "bao", "house": "TAI", "prefix": "A/"},
                           results=[{"id": 6}])
        self.assertIn("passport_number = '' AND house = %s AND prefix = %s", log[1][0])
        self.assertEqual(log[1][1], ["TAI", "A/", 3])

    def test_list_newest_first_with_search(self):
        row = {"id": 1, "username": "bao", "deleted_at": datetime(2026, 12, 11, 1, tzinfo=timezone.utc)}
        rows, log = self._run(web_r2_delete.list_deletes, "E1%", results=[[row]])
        self.assertEqual(rows[0]["deleted_at"], "2026-12-11T01:00:00+00:00")
        self.assertIn("ORDER BY deleted_at DESC", log[0][0])
        self.assertEqual(log[0][1], ["%E1%"] * 4 + [web_r2_delete.LIST_LIMIT])


class EndpointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.modules.setdefault("weasyprint", types.SimpleNamespace(HTML=object))
        from fastapi.testclient import TestClient
        import server
        cls.server = server
        cls.client = TestClient(server.app)

    def setUp(self):
        users = {"user-key": {"id": 1, "username": "bao", "staff_code": "BAO"},
                 "admin-key": {"id": 9, "username": "boss", "staff_code": "ADMIN"}}
        for p in (mock.patch.dict(os.environ, {"ACCESS_GUARD": "enforce", "VISA_API_KEY": "shared"}),
                  mock.patch.object(self.server, "get_web_user_by_api_key", side_effect=users.get)):
            p.start()
            self.addCleanup(p.stop)

    def post(self, path, body, key="user-key"):
        return self.client.post(path, json=body, headers={"X-Api-Key": key})

    def test_check_needs_files(self):
        with mock.patch.object(self.server, "web_folder_stat_call",
                               return_value={"ok": True, "prefix": "E1234567/", "files": 3, "bytes": 9}):
            r = self.post("/web/r2-delete/check", {"house": "hai", "source_prefix": "E1234567"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["house"], r.json()["passport_number"], r.json()["files"]), ("HAI", "E1234567", 3))
        with mock.patch.object(self.server, "web_folder_stat_call",
                               return_value={"ok": True, "prefix": "A/", "files": 0, "bytes": 0}):
            r = self.post("/web/r2-delete/check", {"house": "HAI", "source_prefix": "A"})
        self.assertEqual(r.status_code, 404)
        self.assertIn("không có thư mục A/", r.json()["detail"]["error"])
        r = self.post("/web/r2-delete/check", {"house": "HAI", "source_prefix": "A", "passport_number": "x"})
        self.assertEqual(r.status_code, 400)

    def test_delete_saves_history_only_when_deleted(self):
        done = {"ok": True, "house": "TAI", "prefix": "A/", "files": 2, "bytes": 5}
        with mock.patch.object(self.server, "web_delete_folder_call", return_value=done), \
                mock.patch.object(self.server.web_r2_delete, "add_delete") as add:
            r = self.post("/web/r2-delete", {"house": "TAI", "source_prefix": "A", "passport_number": "e1234567"})
        self.assertEqual(r.status_code, 200)
        entry = add.call_args.args[0]
        self.assertEqual((entry["username"], entry["staff_code"], entry["passport_number"], entry["house"], entry["files"]),
                         ("bao", "BAO", "E1234567", "TAI", 2))
        gone = {"ok": False, "house": "TAI", "error": "Nhà TAI: không có thư mục A/ (hoặc thư mục trống)."}
        with mock.patch.object(self.server, "web_delete_folder_call", return_value=gone), \
                mock.patch.object(self.server.web_r2_delete, "add_delete") as add:
            r = self.post("/web/r2-delete", {"house": "TAI", "source_prefix": "A"})
        self.assertEqual(r.status_code, 404)
        add.assert_not_called()

    def test_history_is_admin_only(self):
        with mock.patch.object(self.server.web_r2_delete, "list_deletes", return_value=[]) as ld:
            self.assertEqual(self.client.get("/web/admin/r2-deletes", headers={"X-Api-Key": "user-key"}).status_code, 403)
            r = self.client.get("/web/admin/r2-deletes?q=E1", headers={"X-Api-Key": "admin-key"})
        self.assertEqual(r.json(), {"ok": True, "items": [], "keep": 3})
        ld.assert_called_once_with("E1")

    def test_instance_endpoint(self):
        with mock.patch.object(self.server, "api_delete_r2_folder", return_value={"ok": False, "error": "not_found"}):
            r = self.client.post("/r2/folders/delete", json={"prefix": "A"}, headers={"X-Api-Key": "shared"})
        self.assertEqual(r.status_code, 404)


if __name__ == "__main__":
    unittest.main()
