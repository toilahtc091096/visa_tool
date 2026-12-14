"""Tab "Cam kết": templates in resources/ + values + signature image -> PDF."""
import io
import json
import os
import re
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest import mock

import docx
from PIL import Image, ImageDraw

from generate_file import commitment as cm

VALUES = {
    "ho_ten": "Nguyễn Thị Đào", "so_ho_chieu": "e01234567", "ngay_cap": "23122024", "noi_cap": "CỤC QLXNC",
    "dia_chi": "BẮC GIANG", "dien_thoai": "0912345678", "ngay_lam": "07/12/2026",
    "gioi_tinh_con": "gái", "ten_con": "A <B> & C", "ngay_sinh_con": "12/12/2005", "so_ho_chieu_con": "p1",
    "noi_dung": "Là con riêng\ncủa tôi", "loai_visa": "thăm thân Q2", "so_visa": "ah123456",
    "han_visa": "22/12/2026", "ly_do": "việc cá nhân",
    "ngay_sinh": "19052007", "quan_he": "mẹ", "visa_xin": "l",
}
SOUTH = {**VALUES, "ten_con": "Nguyễn Thành Đạt", "ngay_lam": "08/12/2026"}


def photo(size=(1200, 800), paper=170) -> bytes:
    img = Image.new("RGB", size, (paper, paper, paper - 8))
    ImageDraw.Draw(img).line([(300, 300), (500, 520), (700, 310), (900, 500)], fill=(20, 30, 120), width=14)
    out = io.BytesIO()
    img.save(out, "JPEG")
    return out.getvalue()


class CommitmentTest(unittest.TestCase):
    def test_every_variable_of_the_docx_has_a_field(self):
        for key, t in cm.TEMPLATES.items():
            xml = zipfile.ZipFile(cm.RESOURCES / t["file"]).read("word/document.xml").decode("utf-8")
            used = set(re.findall(r"\{\{ (\w+) \}\}", xml))
            self.assertEqual(used, set(cm.build_context(key, VALUES, region="south")) | {"chu_ky"}, key)

    def test_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            for key, want in (("camketcon", "Con gái tôi là A <B> & C sinh ngày 12/12/2005 số hộ chiếu P1"),
                              ("donhuyvisa", "Tôi xin hủy visa thăm thân Q2 số AH123456 còn hạn đến ngày 22/12/2026 của tôi.")):
                out = Path(tmp) / f"{key}.docx"
                cm.render_docx(key, VALUES, photo(), out)
                d = docx.Document(str(out))
                text = "\n".join(p.text for p in d.paragraphs)
                self.assertIn(want, text)
                self.assertIn("NGUYỄN THỊ ĐÀO", text)
                self.assertIn("ngày 07 tháng 12 năm 2026", text)
                self.assertNotIn("{{", text)
                self.assertEqual(len(d.inline_shapes), 1)

    def test_render_south(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(cm, "REGION", "south"):
            out = Path(tmp) / "south.docx"
            cm.render_docx("camketmiennam", SOUTH, None, out)
            text = "\n".join(p.text for p in docx.Document(str(out)).paragraphs)
            for want in ("Thứ 3, ngày 08 tháng 12 năm 2026", "Tôi tên là: NGUYỄN THỊ ĐÀO", "Ngày sinh: 19/05/2007",
                         "Là mẹ của cháu:", "Tên là: NGUYỄN THÀNH ĐẠT", "Ngày sinh: 12/12/2005",
                         "Tôi tên NGUYỄN THỊ ĐÀO và con tôi là NGUYỄN THÀNH ĐẠT đang xin visa loại L,"):
                self.assertIn(want, text)
            self.assertNotIn("{{", text)
        ctx = cm.build_context("camketmiennam", {**SOUTH, "ngay_lam": "13/12/2026"}, region="south")
        self.assertEqual(ctx["thu_ky"], "Chủ nhật")

    def test_south_template_only_in_the_south(self):
        self.assertEqual([t["key"] for t in cm.form_spec(region="north")], ["camketcon", "donhuyvisa"])
        self.assertEqual([t["key"] for t in cm.form_spec(region="south")], ["camketcon", "donhuyvisa", "camketmiennam"])
        with self.assertRaisesRegex(cm.CommitmentError, "Mẫu không hợp lệ"):
            cm.build_context("camketmiennam", SOUTH, region="north")

    def test_wrong_values(self):
        for change, word in (({"ho_ten": " "}, "Họ tên"), ({"ngay_cap": "31/02/2024"}, "Ngày cấp"),
                             ({"gioi_tinh_con": "x"}, "Con trai"), ({"noi_dung": "a" * 601}, "quá dài")):
            with self.assertRaisesRegex(cm.CommitmentError, word):
                cm.build_context("camketcon", {**VALUES, **change})
        with self.assertRaises(cm.CommitmentError):
            cm.build_context("../CV", VALUES)

    def test_signature_grey_paper_removed(self):
        img = Image.open(io.BytesIO(cm.clean_signature(photo())))
        alpha = img.getchannel("A")
        self.assertEqual(alpha.getpixel((2, 2)), 0)
        self.assertLess(alpha.histogram()[255] / (img.width * img.height), 0.2)   # only the ink is left
        self.assertAlmostEqual(img.width / img.height, 5.5 / 2.0, places=1)
        with self.assertRaises(cm.CommitmentError):
            cm.clean_signature(b"not an image")

    def test_spec_and_name(self):
        spec = cm.form_spec(date(2026, 12, 13), region="north")
        self.assertEqual([t["key"] for t in spec], ["camketcon", "donhuyvisa"])
        self.assertEqual(next(f for f in spec[0]["fields"] if f["key"] == "ngay_lam")["default"], "13/12/2026")
        self.assertEqual(cm.pdf_name("camketcon", "NGUYỄN THỊ ĐÀO"), "camketcon_NGUYEN-THI-DAO.pdf")


class EndpointTest(unittest.TestCase):
    def setUp(self):
        import server
        from fastapi.testclient import TestClient

        self.client = TestClient(server.app)
        for p in (mock.patch.dict(os.environ, {"ACCESS_GUARD": "enforce", "VISA_API_KEY": "shared"}),
                  mock.patch.object(server, "get_web_user_by_api_key",
                                    side_effect=lambda k: {"username": "bao", "staff": "BAO"} if k == "k" else None)):
            p.start()
            self.addCleanup(p.stop)

    def post(self, values, key="k", **kw):
        return self.client.post("/web/commitment/pdf", headers={"X-Api-Key": key},
                                data={"template": "camketcon", "values": json.dumps(values)}, **kw)

    def test_endpoints(self):
        self.assertEqual(self.client.get("/web/commitment/templates").status_code, 401)
        self.assertEqual(self.post(VALUES, key="x").status_code, 401)
        with mock.patch.object(cm, "REGION", "north"):
            r = self.client.get("/web/commitment/templates", headers={"X-Api-Key": "k"})
        self.assertEqual(len(r.json()["templates"]), 2)
        with mock.patch.object(cm, "convert_docx_to_pdf", side_effect=lambda s, t: Path(t).write_bytes(b"%PDF-x")):
            r = self.post(VALUES, files={"signature": ("ky.jpg", photo(), "image/jpeg")})
            self.assertEqual((r.status_code, r.content), (200, b"%PDF-x"))
            self.assertIn("camketcon_NGUYEN-THI-DAO.pdf", r.headers["content-disposition"])
            self.assertEqual(self.post(VALUES).status_code, 200)   # no signature: room to sign by hand
        r = self.post({})
        self.assertEqual(r.status_code, 400)
        self.assertIn("Chưa điền", r.json()["detail"]["error"])
        self.assertEqual(self.post(VALUES, files={"signature": ("a.jpg", b"zz", "image/jpeg")}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
