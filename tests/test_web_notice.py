import unittest
from datetime import datetime, timezone
from unittest import mock

from database.crud import web_notice


class _Cursor:
    def __init__(self, results, log):
        self.results, self.log, self.rowcount = results, log, 2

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
        self.log, self.results = [], list(results)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def cursor(self, **kw):
        return _Cursor(self.results, self.log)

    def close(self):
        pass


T1 = datetime(2026, 12, 1, 1, tzinfo=timezone.utc)
T2 = datetime(2026, 12, 1, 2, tzinfo=timezone.utc)


class NoticeTest(unittest.TestCase):
    def _run(self, fn, results, *args):
        conn = _Conn(results)
        with mock.patch.object(web_notice, "get_connection", return_value=conn):
            return fn(*args), conn.log

    def test_staff_sees_only_own_records_both_kinds(self):
        status_row = {"id": 7, "full_name": "A", "passport_number": "E1", "visa_type": "L30", "house": "HAI",
                      "staff_code": "BAO", "status": "needs_fix", "application_code": "", "is_new": False, "at": T2}
        change_row = {"change_id": 40, "id": 8, "full_name": "B", "passport_number": "E2", "visa_type": "M",
                      "house": "HAI", "staff_code": "BAO", "status": "approved", "before": "under_review",
                      "application_code": "", "is_new": True, "at": T1}
        results = [{"last_change_id": 30}, {"n": 0}, {"n": 1}, [status_row], [change_row]]
        out, log = self._run(web_notice.list_notices, results, "bao", "bao")
        self.assertEqual(out["unread"], 1)
        self.assertEqual(out["last_change_id"], 40)
        # unread first, then newest
        self.assertEqual([(i["kind"], i["id"]) for i in out["items"]], [("change", 8), ("status", 7)])
        self.assertEqual(out["items"][0]["at"], "2026-12-01T01:00:00+00:00")
        status_count, change_count = log[1], log[2]
        self.assertIn("vr.staff_code = %s", status_count[0])
        self.assertEqual(status_count[1], ["bao", ["needs_fix"], "BAO"])
        # changes into a notice status are left out (the status notice shows them); only after the watermark
        self.assertIn("NOT (c.after_status = ANY(%s))", change_count[0])
        self.assertEqual(change_count[1], [["needs_fix"], "BAO", 30])

    def test_admin_sees_every_house(self):
        out, log = self._run(web_notice.list_notices, [None, {"n": 0}, {"n": 0}, [], []], "admin", "ADMIN")
        self.assertEqual(out, {"unread": 0, "items": [], "last_change_id": 0})
        self.assertNotIn("staff_code = %s", log[1][0])
        self.assertEqual(log[1][1], ["admin", ["needs_fix"]])

    def test_mark_seen_records_and_changes(self):
        added, log = self._run(web_notice.mark_seen, [], "bao", "BAO", [3, "4", "x"], 55)
        self.assertEqual(added, 2)
        self.assertTrue(log[0][0].startswith("DELETE FROM web_notice_seen"))
        self.assertTrue(log[1][0].startswith("DELETE FROM visa_status_changes"))
        self.assertIn("GREATEST", log[2][0])
        self.assertEqual(log[2][1], ["bao", 55])
        self.assertEqual(log[3][1], ["bao", [3, 4], ["needs_fix"], "BAO"])

    def test_mark_seen_without_anything_only_cleans(self):
        added, log = self._run(web_notice.mark_seen, [], "bao", "BAO", [], "bad")
        self.assertEqual(added, 0)
        self.assertEqual(len(log), 2)


if __name__ == "__main__":
    unittest.main()
