import unittest
from unittest import mock

from hk import session as hs
from hk.immd_client import ImmdError


class FakeClient:
    def __init__(self, code="AB12", fail_ticket=False):
        self.code = code
        self.fail_ticket = fail_ticket
        self.renewed = 0
        self.released = 0
        self.reloads = 0

    def open_ticket(self):
        if self.fail_ticket:
            raise ImmdError("ticket", "busy")
        return "838-x"

    def renew_ticket(self):
        self.renewed += 1

    def release_ticket(self):
        self.released += 1

    def new_captcha(self):
        return "cid"

    def captcha_image(self, captcha_id, reload=False):
        self.reloads += reload
        return b"jpeg"

    def validate_captcha(self, captcha_id, code):
        return code.strip().upper() == self.code

    def new_trn(self):
        return "1" * 16, "2" * 16


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class SessionStoreTest(unittest.TestCase):
    def setUp(self):
        self.clients = []
        self.clock = Clock()

        def factory():
            c = FakeClient()
            self.clients.append(c)
            return c
        self.store = hs.HkSessionStore(client_factory=factory, clock=self.clock)
        p = [mock.patch.object(hs, "log_event"), mock.patch.object(self.store, "_ensure_keeper")]
        for x in p:
            x.start()
            self.addCleanup(x.stop)

    def test_start_gives_captcha_image(self):
        d = self.store.start("bao")
        self.assertEqual(d["state"], hs.STATE_CAPTCHA)
        self.assertTrue(d["captcha_image"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(self.clients[0].renewed, 1)

    def test_wrong_then_right_code(self):
        sid = self.store.start("bao")["session_id"]
        wrong = self.store.submit_captcha(sid, "bao", "zzzz")
        self.assertFalse(wrong["ok"])
        self.assertIn("captcha_image", wrong)
        self.assertEqual(self.clients[0].reloads, 1)
        ok = self.store.submit_captcha(sid, "bao", "ab12")
        self.assertTrue(ok["ok"])
        self.assertEqual((ok["state"], ok["trn"]), (hs.STATE_READY, "1" * 16))
        s = self.store.get(sid, "bao")
        self.assertEqual(s.alt_trn, "2" * 16)

    def test_too_many_wrong_codes_close_the_session(self):
        sid = self.store.start("bao")["session_id"]
        for _ in range(hs.MAX_CAPTCHA_TRIES - 1):
            self.store.submit_captcha(sid, "bao", "zzzz")
        with self.assertRaises(hs.HkSessionError):
            self.store.submit_captcha(sid, "bao", "zzzz")
        self.assertEqual(self.clients[0].released, 1)
        with self.assertRaises(hs.HkSessionError):
            self.store.get(sid, "bao")

    def test_other_user_cannot_see_session_but_admin_can(self):
        sid = self.store.start("bao")["session_id"]
        with self.assertRaises(hs.HkSessionError) as cm:
            self.store.get(sid, "long")
        self.assertEqual(cm.exception.status, 404)
        self.assertEqual(self.store.get(sid, "admin", is_admin=True).username, "bao")
        self.assertEqual(len(self.store.list_for("long")), 0)
        self.assertEqual(len(self.store.list_for("admin", is_admin=True)), 1)

    def test_limit_per_user(self):
        for _ in range(hs.MAX_PER_USER):
            self.store.start("bao")
        with self.assertRaises(hs.HkSessionError):
            self.store.start("bao")
        self.store.start("long")    # others are not affected

    def test_ticket_failure_is_502(self):
        store = hs.HkSessionStore(client_factory=lambda: FakeClient(fail_ticket=True), clock=self.clock)
        with self.assertRaises(hs.HkSessionError) as cm:
            store.start("bao")
        self.assertEqual(cm.exception.status, 502)

    def test_keeper_renews_then_releases_idle(self):
        sid = self.store.start("bao")["session_id"]
        c = self.clients[0]
        self.clock.now += hs.RENEW_EVERY
        self.store.tick()
        self.assertEqual(c.renewed, 2)
        self.clock.now += hs.IDLE_LIMIT
        self.store.tick()
        self.assertEqual(c.released, 1)
        with self.assertRaises(hs.HkSessionError):
            self.store.get(sid, "bao")

    def test_close(self):
        sid = self.store.start("bao")["session_id"]
        self.store.close(sid, "bao")
        self.assertEqual(self.clients[0].released, 1)
        self.assertEqual(self.store.list_for("bao"), [])


if __name__ == "__main__":
    unittest.main()
