import unittest
from datetime import datetime, timezone
from unittest import mock

from database.crud import admin_report, web_star


class _Cursor:
    def __init__(self, conn):
        self.conn, self.rowcount = conn, 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.conn.log.append((" ".join(sql.split()), list(params or [])))
        self.rowcount = self.conn.rowcounts.pop(0) if self.conn.rowcounts else 0

    def fetchone(self):
        return self.conn.results.pop(0)

    def fetchall(self):
        return self.conn.results.pop(0)


class _Conn:
    def __init__(self, results=(), rowcounts=()):
        self.log, self.results, self.rowcounts = [], list(results), list(rowcounts)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def cursor(self, **kw):
        return _Cursor(self)

    def close(self):
        pass


T1 = datetime(2026, 12, 1, 1, tzinfo=timezone.utc)


class StarTest(unittest.TestCase):
    def _run(self, fn, *args, results=(), rowcounts=()):
        conn = _Conn(results, rowcounts)
        with mock.patch.object(web_star, "get_connection", return_value=conn):
            return fn(*args), conn.log

    def test_staff_stars_only_own_records_from_the_newest_change(self):
        ok, log = self._run(web_star.set_star, "bao", "bao", 7, True, rowcounts=[1])
        self.assertTrue(ok)
        sql, params = log[0]
        self.assertIn("COALESCE((SELECT MAX(id) FROM visa_status_changes), 0)", sql)
        self.assertIn("vr.staff_code = %s", sql)
        self.assertEqual(params, ["bao", 7, "BAO"])

    def test_admin_stars_any_record(self):
        ok, log = self._run(web_star.set_star, "admin", "ADMIN", 7, True, rowcounts=[1])
        self.assertTrue(ok)
        self.assertNotIn("staff_code", log[0][0])
        self.assertEqual(log[0][1], ["admin", 7])

    def test_record_out_of_scope_is_refused(self):
        ok, log = self._run(web_star.set_star, "bao", "BAO", 9, True, results=[None], rowcounts=[0, 0])
        self.assertFalse(ok)
        ok, _ = self._run(web_star.set_star, "bao", "BAO", 9, True, results=[{"?column?": 1}], rowcounts=[0, 1])
        self.assertTrue(ok)  # already starred

    def test_unstar_deletes_only_own_star(self):
        ok, log = self._run(web_star.set_star, "bao", "BAO", 7, False)
        self.assertTrue(ok)
        self.assertEqual(log[0], ("DELETE FROM web_stars WHERE username = %s AND registration_id = %s", ["bao", 7]))

    def test_changes_after_the_seen_mark(self):
        row = {"change_id": 41, "id": 7, "house": "HAI", "passport_number": "E1", "full_name": "A", "visa_type": "L30",
               "application_code": "", "before": "under_review", "status": "approved", "at": T1}
        out, log = self._run(web_star.list_changes, "bao", results=[[row, {**row, "change_id": 40, "at": None}]])
        self.assertEqual(out["last_change_id"], 41)
        self.assertEqual(out["items"][0]["at"], "2026-12-01T01:00:00+00:00")
        self.assertEqual(out["items"][1]["at"], "")
        self.assertIn("c.id > s.last_change_id", log[0][0])
        self.assertIn("WHERE s.username = %s", log[0][0])
        self.assertEqual(log[0][1], ["bao", web_star.LIST_LIMIT])
        out, _ = self._run(web_star.list_changes, "bao", results=[[]])
        self.assertEqual(out, {"items": [], "last_change_id": 0})

    def test_seen_moves_the_mark_forward_only(self):
        n, log = self._run(web_star.mark_seen, "bao", "41", rowcounts=[0, 3])
        self.assertEqual(n, 3)
        self.assertIn("DELETE FROM web_stars", log[0][0])
        self.assertEqual(log[1], ("UPDATE web_stars SET last_change_id = %s WHERE username = %s AND last_change_id < %s",
                                  [41, "bao", 41]))
        n, log = self._run(web_star.mark_seen, "bao", "x")
        self.assertEqual((n, len(log)), (0, 1))


class RecordStarTest(unittest.TestCase):
    def _records(self, filters, username):
        seen = []
        with mock.patch.object(admin_report, "_fetch_all",
                               side_effect=lambda sql, params: seen.append((sql, params)) or
                               [{"id": 1, "created_at": None, "updated_at": None, "starred": True, "total_count": 1}]):
            out = admin_report.list_records(filters, username=username)
        return out, seen[0]

    def test_starred_flag_of_the_user(self):
        out, (sql, params) = self._records({}, "bao")
        self.assertEqual(out["items"][0]["starred"], 1)
        self.assertIn("ws.username = %s AND ws.registration_id = vr.id) AS starred", sql)
        self.assertEqual(params[0], "bao")

    def test_star_filter(self):
        _, (sql, params) = self._records({"star": "1", "house": "hai"}, "bao")
        self.assertEqual(sql.count("ws.username = %s"), 2)
        self.assertEqual(params, ["bao", "HAI", "bao", 50, 0])
        _, (sql, _) = self._records({"star": "1"}, "")  # no user: no filter
        self.assertEqual(sql.count("ws.username = %s"), 1)


if __name__ == "__main__":
    unittest.main()
