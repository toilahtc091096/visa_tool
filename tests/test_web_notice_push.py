import asyncio
import unittest
from pathlib import Path
from unittest import mock

from services import web_notice_push as push


class PushTest(unittest.TestCase):
    def test_wake_reaches_each_open_page_once(self):
        async def run():
            with mock.patch.object(push, "_ensure_thread"):
                a, b = push.subscribe(), push.subscribe()
                push.wake_all()
                push.wake_all()  # a second change before the page read: still one wake-up
                await asyncio.sleep(0)
                got = (a.qsize(), b.qsize(), await a.get())
                push.unsubscribe(a)
                push.unsubscribe(b)
                push.wake_all()
                await asyncio.sleep(0)
                return got, a.qsize(), len(push._subscribers)

        (sizes_a, sizes_b, msg), after, left = asyncio.run(run())
        self.assertEqual((sizes_a, sizes_b, msg), (1, 1, "changed"))
        self.assertEqual((after, left), (0, 0))

    def test_schema_has_notify_trigger(self):
        ddl = (Path(__file__).resolve().parents[1] / "database" / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("pg_notify('web_notice'", ddl)
        self.assertIn("UPDATE OF status ON visa_registrations", ddl)
        self.assertIn("CREATE TABLE IF NOT EXISTS web_notice_seen", ddl)


if __name__ == "__main__":
    unittest.main()
