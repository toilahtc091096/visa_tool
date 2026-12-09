"""SaveFamilyInfo refused (HTTP 500): the run reports COVA's error instead of crashing
on "Object of type Response is not JSON serializable"."""
import asyncio
import sys
import types
import unittest
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.modules.setdefault("weasyprint", types.SimpleNamespace(HTML=object, CSS=object))

import constants  # noqa: E402,F401
from flows.flow_step import step_07_upload_files  # noqa: E402,F401  (app import order)
from api import family  # noqa: E402
from flows.flow_step.common import check_api_result  # noqa: E402
from utils.app_logging import log_event  # noqa: E402


class _Body:  # asdict() needs a dataclass: patch it out
    pass


class FamilyApiErrorTest(unittest.TestCase):
    def _call(self, status, payload):
        def handler(request):
            return httpx.Response(status, json=payload)

        async def go():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                orig = family.asdict
                family.asdict = lambda b: {}
                try:
                    return await family.api_save_family_info(client, "t", "s", _Body())
                finally:
                    family.asdict = orig

        return asyncio.run(go())

    def test_http_500_gives_cova_error_text(self):
        body = {"Response": {"Error": {"Code": "INTERNAL_ERROR", "Message": "birthCity invalid"}}}
        ok, meta = self._call(500, body)
        self.assertFalse(ok)
        self.assertEqual(meta["status_code"], 500)
        self.assertEqual(meta["response"], body)
        self.assertIsInstance(meta["error"], str)

        ctx = types.SimpleNamespace(step="save_family_info", error=None)
        self.assertFalse(asyncio.run(check_api_result(ctx, ok, meta)))  # no TypeError
        self.assertEqual(ctx.error["error"]["message"], "birthCity invalid")
        self.assertEqual(ctx.error["status_code"], 500)

    def test_spouse_birth_county_only_for_china(self):
        from flows.flow_payloads import _infor_spouse_entry

        vn = _infor_spouse_entry("TRUONG", "THI", "VNM", "1984-02-08", "VNM", "DA NANG", "DA NANG", "")
        self.assertNotIn("birthCounty", vn)
        self.assertEqual(vn["birthCity"], "DA NANG")
        cn = _infor_spouse_entry("WANG", "WEI", "CHN", "1984-02-08", "CHN", "440300", "440306", "")
        self.assertEqual(cn["birthCounty"], "440306")

    def test_log_event_never_crashes_on_odd_values(self):
        log_event({"step": "x", "error": httpx.Response(500)})


if __name__ == "__main__":
    unittest.main()
