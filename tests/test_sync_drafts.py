"""Sync: a record the passport search does not find but that is in GetDraftList is a draft,
not "api need new token" (wrong house)."""
import asyncio
import sys
import types
import unittest
from unittest import mock

sys.modules.setdefault("weasyprint", types.SimpleNamespace(HTML=object, CSS=object))

from services import visa_registration_sync as sync  # noqa: E402


def _row(i, passport, applyid):
    return {"id": i, "status": "draft", "passport_number": passport, "first_applyid": applyid,
            "full_name": f"N{i}", "visa_type": "L30", "payload": {}}


class SyncDraftListTest(unittest.TestCase):
    def _run(self, drafts):
        rows = [_row(1, "E1", "A1"), _row(2, "E2", "A2"), _row(3, "E3", "A3")]
        updates = []
        with mock.patch.object(sync, "list_visa_registrations_by_status",
                               side_effect=lambda s, include_skipped=True: rows if s == "draft" else []), \
             mock.patch.object(sync, "load_login_payload", return_value={"token": "t", "tmpSecret": "s"}), \
             mock.patch.object(sync, "load_authorization", return_value="auth"), \
             mock.patch.object(sync, "api_get_online_application_list_by_passport",
                               new=mock.AsyncMock(return_value=(True, {"response": {"rows": []}}))), \
             mock.patch.object(sync, "api_list_all_drafts", new=mock.AsyncMock(return_value=drafts)), \
             mock.patch.object(sync, "batch_update_visa_registration_status_and_payload",
                               side_effect=lambda u: updates.extend(u) or len(u)), \
             mock.patch.object(sync, "cleanup_approved_r2", return_value={}):
            summary = asyncio.run(sync.sync_draft_visa_registrations(skip_google_sheet=True))
        return summary, updates

    def test_draft_by_applyid_or_passport_is_not_skipped(self):
        drafts = (True, [{"applyid": "A1", "name": "N1"}, {"applyid": "X", "passportNo": "E2"}], "")
        summary, updates = self._run(drafts)
        self.assertEqual(sorted(u["record_id"] for u in updates), [1, 2])
        self.assertTrue(all(u["status"] == "draft" for u in updates))
        reasons = {it["id"]: it.get("reason") for it in summary["items"]}
        self.assertEqual(reasons[3], "api need new token")
        self.assertEqual(summary["draft_list"], {"ok": True, "count": 2, "error": ""})

    def test_draft_list_failure_keeps_old_behaviour(self):
        summary, updates = self._run((False, [], "HTTP 401"))
        self.assertEqual(updates, [])
        self.assertEqual(summary["skipped"], 3)
        self.assertFalse(summary["draft_list"]["ok"])


class ListAllDraftsTest(unittest.TestCase):
    def test_reads_every_page(self):
        import httpx
        from api.draft import api_list_all_drafts

        def handler(request):
            import json
            page = json.loads(request.content)["PageNumber"]
            rows = [{"applyid": f"P{page}-{i}"} for i in range(2 if page < 3 else 1)]
            return httpx.Response(200, json={"Response": {"Data": {"total": "5", "list": rows}}})

        async def go():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
                return await api_list_all_drafts(c, "t", "s", page_size=2)

        ok, items, err = asyncio.run(go())
        self.assertTrue(ok)
        self.assertEqual(len(items), 5)
        self.assertEqual(err, "")

    def test_cova_error_is_reported(self):
        import httpx
        from api.draft import api_list_all_drafts

        def handler(request):
            return httpx.Response(200, json={"Response": {"Error": {"Code": "AuthFailure"}}})

        async def go():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
                return await api_list_all_drafts(c, "t", "s")

        ok, items, err = asyncio.run(go())
        self.assertFalse(ok)
        self.assertIn("AuthFailure", err)


if __name__ == "__main__":
    unittest.main()
