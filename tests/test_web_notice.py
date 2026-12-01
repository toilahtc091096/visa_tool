import unittest
from datetime import datetime, timezone
from unittest import mock

from database.crud import web_notice


class _Cursor:
    def __init__(self, results, log):
        self.results, self.log, self.rowcount = list(results), log, 2

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.log.append((" ".join(sql.split()), list(params or [])))

    def fetchone(self):
        return self.results.pop(0)

    def fetchall(self):
        return self.results.pop(0)


class _Conn:
    def __init__(self, results):
        self.log, self.results = [], results

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def cursor(self, **kw):
        return _Cursor(self.results, self.log)

    def close(self):
        pass


class NoticeTest(unittest.TestCase):
    def _run(self, fn, results, *args):
        conn = _Conn(results)
        with mock.patch.object(web_notice, "get_connection", return_value=conn):
            return fn(*args), conn.log

    def test_staff_sees_only_own_records(self):
        row = {"id": 7, "full_name": "A", "passport_number": "E1", "visa_type": "L30", "house": "HAI",
               "staff_code": "BAO", "status": "needs_fix", "application_code": "", "is_new": True,
               "updated_at": datetime(2026, 12, 1, tzinfo=timezone.utc)}
        out, log = self._run(web_notice.list_notices, [{"n": 1}, [row]], "bao", "bao")
        self.assertEqual(out["unread"], 1)
        self.assertEqual(out["items"][0]["updated_at"], "2026-12-01T00:00:00+00:00")
        count_sql, count_params = log[0]
        self.assertIn("vr.staff_code = %s", count_sql)
        self.assertIn("s.username IS NULL", count_sql)
        self.assertEqual(count_params, ["bao", ["needs_fix"], "BAO"])

    def test_admin_sees_every_house(self):
        _, log = self._run(web_notice.list_notices, [{"n": 0}, []], "admin", "ADMIN")
        self.assertNotIn("staff_code = %s", log[0][0])
        self.assertEqual(log[0][1], ["admin", ["needs_fix"]])

    def test_mark_seen_drops_stale_and_scopes(self):
        added, log = self._run(web_notice.mark_seen, [], "bao", "BAO", [3, "4", "x"])
        self.assertEqual(added, 2)
        self.assertTrue(log[0][0].startswith("DELETE FROM web_notice_seen"))
        self.assertIn("ON CONFLICT DO NOTHING", log[1][0])
        self.assertEqual(log[1][1], ["bao", [3, 4], ["needs_fix"], "BAO"])

    def test_mark_seen_without_ids_only_cleans(self):
        added, log = self._run(web_notice.mark_seen, [], "bao", "BAO", [])
        self.assertEqual(added, 0)
        self.assertEqual(len(log), 1)


if __name__ == "__main__":
    unittest.main()
