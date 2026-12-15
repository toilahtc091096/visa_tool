"""hk/jobs.py + /web/hk/jobs, /hk/jobs/* (docs/hk_spec.md HK-F3), with an in-memory DB and R2."""
import base64
import copy
import io
import os
import sys
import types
import unittest
from unittest import mock

from PIL import Image


def _jpeg(w=2000, h=1500, color="white", fmt="JPEG"):
    out = io.BytesIO()
    Image.new("RGB", (w, h), color).save(out, fmt)
    return out.getvalue()


def _pdf(pages=2):
    import fitz
    doc = fitz.open()
    for _ in range(pages):
        doc.new_page(width=595, height=842)
    data = doc.tobytes()
    doc.close()
    return data


FILES = [
    {"name": "anh_the.png", "bytes": 100, "kind": "photo"},
    {"name": "chu_ky.png", "bytes": 100, "kind": "signature"},
    {"name": "IMG_1.jpg", "bytes": 100, "kind": ""},
    {"name": "xn_so_du.pdf", "bytes": 100, "kind": "xn_so_du"},
    {"name": "khac.pdf", "bytes": 100, "kind": "khac"},
]


class FakeDb:
    def __init__(self):
        self.rows = {}

    def create_job(self, job_id, entry):
        self.rows[job_id] = {"job_id": job_id, "error": "", "result_json": {}, "created_at": "2026-12-15T10:00:00",
                             **copy.deepcopy(entry)}

    def get_job(self, job_id):
        return copy.deepcopy(self.rows.get(job_id))

    def update_job(self, job_id, changes):
        self.rows[job_id].update(copy.deepcopy(changes))
        return self.get_job(job_id)

    def add_step(self, job_id, step):
        self.rows[job_id]["steps_json"].append(step)

    def list_jobs(self, created_by="", limit=30):
        return [r for r in self.rows.values() if not created_by or r["created_by"] == created_by]


class HkJobsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.modules.setdefault("weasyprint", types.SimpleNamespace(HTML=object))
        from fastapi.testclient import TestClient
        import server
        from hk import jobs, web_routes
        cls.jobs, cls.routes = jobs, web_routes
        cls.client = TestClient(server.app)

    def setUp(self):
        self.db = FakeDb()
        self.r2 = {}
        users = {"user-key": {"id": 1, "username": "bao", "staff_code": "BAO"},
                 "long-key": {"id": 2, "username": "long", "staff_code": "LONG"}}
        self.posted = []
        self.drafts = []
        resp = types.SimpleNamespace(status_code=200, text="ok")
        for x in (
            mock.patch.dict(os.environ, {"ACCESS_GUARD": "enforce", "VISA_API_KEY": "shared", "PORT": "10000",
                                         "N8N_HK_START_WEBHOOK_URL": "https://n8n.example/webhook/visa-hk-start"}),
            mock.patch.object(self.routes, "get_web_user_by_api_key", side_effect=lambda k: users.get(k)),
            mock.patch.object(self.jobs, "hk_job", self.db),
            mock.patch.object(self.routes, "hk_job", self.db),
            mock.patch.object(self.jobs, "current_house", return_value="HAI"),
            mock.patch.object(self.jobs, "r2_put", side_effect=lambda k, d, ct="": self.r2.__setitem__(k, d)),
            mock.patch.object(self.jobs, "r2_get", side_effect=lambda k: self.r2[k]),
            mock.patch.object(self.jobs, "log_event"),
            mock.patch.object(self.jobs.hk_application, "save_draft", side_effect=lambda e: self.drafts.append(e) or 5),
            mock.patch.object(self.jobs.requests, "post", side_effect=lambda url, **kw: self.posted.append((url, kw)) or resp),
        ):
            x.start()
            self.addCleanup(x.stop)

    def post(self, path, body=None, key="user-key", **kw):
        return self.client.post(path, json=body, headers={"X-Api-Key": key}, **kw)

    def get(self, path, key="user-key"):
        return self.client.get(path, headers={"X-Api-Key": key})

    def _job(self, files=FILES):
        r = self.post("/web/hk/jobs", {"folder": "NGUYEN VAN A", "files": files, "form": {"email": "a@b.cc"}})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["job_id"]

    def _upload_all(self, job_id):
        content = {"anh_the.png": _jpeg(fmt="PNG"), "chu_ky.png": _jpeg(500, 300, fmt="PNG"), "IMG_1.jpg": _jpeg(),
                   "xn_so_du.pdf": _pdf(6), "khac.pdf": _pdf(1)}
        for name, data in content.items():
            r = self.client.post(f"/web/hk/jobs/{job_id}/files", files={"file": (name, data)}, headers={"X-Api-Key": "user-key"})
            self.assertEqual(r.status_code, 200, r.text)
        return content

    def test_create_checks_files(self):
        bad = [{"name": "a/b.jpg", "bytes": 1, "kind": ""}, {"name": "x.docx", "bytes": 1, "kind": ""},
               {"name": "y.jpg", "bytes": 0, "kind": "zzz"}]
        r = self.post("/web/hk/jobs", {"files": bad})
        self.assertEqual(r.status_code, 400)
        err = r.json()["detail"]["error"]
        for part in ("không hợp lệ: a/b.jpg", "x.docx: định dạng", "y.jpg: cỡ", "loại không biết", "ảnh thẻ", "chữ ký"):
            self.assertIn(part, err)
        self.assertEqual(self.post("/web/hk/jobs", {"files": FILES}, key="shared").status_code, 401)

    def test_flow_upload_start_ai_input_result(self):
        job_id = self._job()
        job = self.db.rows[job_id]
        self.assertEqual((job["prefix"], job["house"], job["created_by"]), (f"hk_jobs/{job_id}/", "HAI", "bao"))

        self.assertEqual(self.post(f"/web/hk/jobs/{job_id}/start").status_code, 400)        # files missing
        self._upload_all(job_id)
        self.assertEqual(set(self.r2), {f"hk_jobs/{job_id}/{f['name']}" for f in FILES})
        r = self.client.post(f"/web/hk/jobs/{job_id}/files", files={"file": ("other.jpg", b"x")}, headers={"X-Api-Key": "user-key"})
        self.assertEqual(r.status_code, 400)                                                  # not in the list
        self.assertEqual(self.get(f"/web/hk/jobs/{job_id}", key="long-key").status_code, 404)  # not his job

        r = self.post(f"/web/hk/jobs/{job_id}/start")
        self.assertEqual(r.status_code, 200, r.text)
        url, kw = self.posted[0]
        self.assertEqual(url, "https://n8n.example/webhook/visa-hk-start")
        self.assertEqual(kw["headers"]["X-Api-Key"], "shared")
        self.assertEqual((kw["json"]["job_id"], kw["json"]["staff"], kw["json"]["api_port"]), (job_id, "BAO", "10000"))
        self.assertEqual(self.post(f"/web/hk/jobs/{job_id}/start").status_code, 409)

        # n8n: shared key, not the user key
        self.assertEqual(self.get(f"/hk/jobs/{job_id}/ai-input", key="user-key").status_code, 401)
        ai = self.get(f"/hk/jobs/{job_id}/ai-input", key="shared").json()
        by = {f["name"]: f for f in ai["files"]}
        self.assertEqual({n: f["needs"] for n, f in by.items()},
                         {"anh_the.png": "photo", "chu_ky.png": "none", "IMG_1.jpg": "classify", "xn_so_du.pdf": "read", "khac.pdf": "none"})
        self.assertTrue(by["anh_the.png"]["original"])
        self.assertEqual(len(by["xn_so_du.pdf"]["pages"]), self.jobs.MAX_PAGES)               # 6 pages -> first 4
        page = Image.open(io.BytesIO(base64.b64decode(by["IMG_1.jpg"]["pages"][0])))
        self.assertEqual((page.format, max(page.size)), ("JPEG", self.jobs.AI_EDGE))

        self.assertTrue(self.post(f"/hk/jobs/{job_id}/progress", {"step": "classified", "message": "x"}, key="shared").json()["ok"])
        res = {"files": [{"name": "IMG_1.jpg", "kind": "passport", "by": "ai", "confidence": 0.9, "data": {"passport_no": "C1"}},
                         {"name": "anh_the.jpg", "renamed_from": "anh_the.png", "kind": "photo", "by": "prefix"},
                         {"name": "la.jpg", "kind": "khac"},
                         {"name": "xn_so_du.pdf", "kind": "weird"}], "notes": ["ok"]}
        self.assertEqual(self.post(f"/hk/jobs/{job_id}/result", res, key="shared").json()["files"], 3)
        st = self.get(f"/web/hk/jobs/{job_id}").json()
        self.assertEqual(st["status"], "done")
        self.assertEqual([f["kind"] for f in st["result"]["files"]], ["passport", "photo", "khac"])
        self.assertEqual([s["step"] for s in st["steps"]], ["created", "sent", "classified", "done"])
        self.assertEqual(len(self.get("/web/hk/jobs").json()["jobs"]), 1)
        # history row right away: what was read about the customer (only passport_no here) + form email
        self.assertEqual({k: self.drafts[-1][k] for k in ("job_id", "passport_no", "email", "created_by")},
                         {"job_id": job_id, "passport_no": "C1", "email": "", "created_by": "bao"})

    def test_customer_dob_saved_and_db_error_does_not_break_result(self):
        job_id = self._job()
        data = {"surname": "NGUYEN", "given_names": "VAN A", "dob": "01/02/1990", "passport_no": "C0000000"}
        self.post(f"/hk/jobs/{job_id}/result", {"files": [{"name": "IMG_1.jpg", "kind": "passport", "data": data}]}, key="shared")
        self.assertEqual((self.drafts[-1]["full_name"], self.drafts[-1]["dob"]), ("NGUYEN VAN A", "01/02/1990"))
        with mock.patch.object(self.jobs.hk_application, "save_draft", side_effect=RuntimeError("db down")):
            r = self.post(f"/hk/jobs/{job_id}/result", {"files": [{"name": "IMG_1.jpg", "kind": "passport", "data": data}]}, key="shared")
        self.assertEqual(r.status_code, 200)

    def test_case_endpoint_copies_system_ticket_and_hotel(self):
        job_id = self._job()
        self.assertEqual(self.post(f"/web/hk/jobs/{job_id}/case").status_code, 409)          # not read yet
        self.post(f"/hk/jobs/{job_id}/result", {"files": [
            {"name": "IMG_1.jpg", "kind": "passport", "data": {"passport_no": "C1"}},
            {"name": "chu_ky.png", "kind": "signature"}]}, key="shared")
        r = self.post(f"/web/hk/jobs/{job_id}/case")
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual(d["body"]["r2_folder"], f"hk_jobs/{job_id}")
        self.assertIn("Ngày sinh (hộ chiếu)", d["missing"])
        for name in ("ve_he_thong.pdf", "dat_phong_he_thong.pdf"):
            self.assertTrue(self.r2[f"hk_jobs/{job_id}/{name}"].startswith(b"%PDF"))
        self.assertEqual(self.post(f"/web/hk/jobs/{job_id}/case", key="long-key").status_code, 404)

    def test_progress_error_marks_job(self):
        job_id = self._job()
        self.post(f"/hk/jobs/{job_id}/progress", {"step": "error", "message": "OpenAI 500"}, key="shared")
        st = self.get(f"/web/hk/jobs/{job_id}").json()
        self.assertEqual((st["status"], st["error"]), ("error", "OpenAI 500"))

    def test_start_without_webhook_url(self):
        job_id = self._job()
        self._upload_all(job_id)
        with mock.patch.dict(os.environ, {"N8N_HK_START_WEBHOOK_URL": ""}):
            r = self.post(f"/web/hk/jobs/{job_id}/start")
        self.assertEqual(r.status_code, 500)
        self.assertIn("N8N_HK_START_WEBHOOK_URL", r.json()["detail"]["error"])

    def test_bad_files_become_errors_not_crashes(self):
        self.assertEqual(self.jobs.needs_of("photo", "a.JPG"), "none")
        with self.assertRaises(ValueError):
            self.jobs.ai_pages("x.pdf", b"not a pdf")
        with self.assertRaises(ValueError):
            self.jobs.ai_pages("x.jpg", b"not an image")


if __name__ == "__main__":
    unittest.main()
