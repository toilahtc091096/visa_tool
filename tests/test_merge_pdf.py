"""merge_files_to_pdf: images are shrunk so the merged PDF stays under the COVA-safe size."""
import os
import sys
import tempfile
import types
import unittest
from io import BytesIO
from pathlib import Path
from unittest import mock

import fitz
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.modules.setdefault("weasyprint", types.SimpleNamespace(HTML=object, CSS=object))

import constants  # noqa: E402,F401  (same import order as the app: avoids a circular import)
from flows.flow_step import step_07_upload_files  # noqa: E402,F401
from utils import upload_file  # noqa: E402


def _photo(path: Path, w: int = 4000, h: int = 3000) -> None:
    """Noisy JPEG (hard to compress, like a phone photo of a document)."""
    Image.frombytes("RGB", (w, h), os.urandom(w * h * 3)).save(path, format="JPEG", quality=95)


class MergePdfTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        patcher = mock.patch.object(upload_file, "_CURRENT_DATA_FOLDER", self.dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_big_photos_fit_the_budget(self):
        files = []
        for i in range(7):
            p = self.dir / f"qcm_{i + 1}.jpg"
            _photo(p)
            files.append(p)
        raw = sum(p.stat().st_size for p in files)
        self.assertGreater(raw, 12 * 1024 * 1024)  # like the failing case (~12 MB)

        out = upload_file.merge_files_to_pdf(files, "quan_he_qcm.pdf")

        self.assertIsNotNone(out)
        self.assertLessEqual(out.stat().st_size, upload_file.MERGED_PDF_MAX_BYTES)
        with fitz.open(str(out)) as doc:
            self.assertEqual(doc.page_count, 7)

    def test_small_image_keeps_size_and_pdf_pages_are_kept(self):
        img = self.dir / "qcm_1.jpg"
        Image.new("RGB", (800, 600), "white").save(img, format="JPEG")
        pdf = self.dir / "qcm_2.pdf"
        with fitz.open() as d:
            d.new_page()
            d.new_page()
            d.save(str(pdf))

        out = upload_file.merge_files_to_pdf([pdf, img], "x.pdf")

        with fitz.open(str(out)) as doc:
            self.assertEqual(doc.page_count, 3)  # 1 image + 2 PDF pages, sorted by name
            # the small image is not enlarged
            self.assertEqual(doc[0].get_images()[0][2], 800)  # image width in px

    def test_all_pages_same_width(self):
        big = self.dir / "a_passport.jpg"
        Image.new("RGB", (1860, 2560), "white").save(big, format="JPEG")
        small = self.dir / "b_stamp.jpg"
        Image.new("RGB", (952, 1380), "white").save(small, format="JPEG")
        pdf = self.dir / "c_doc.pdf"
        with fitz.open() as d:
            d.new_page(width=842, height=595)  # A4 landscape
            d.save(str(pdf))

        out = upload_file.merge_files_to_pdf([big, small, pdf], "w.pdf")

        with fitz.open(str(out)) as doc:
            widths = [round(p.rect.width) for p in doc]
            self.assertEqual(widths, [round(upload_file.MERGED_PAGE_WIDTH)] * 3)
            # height follows each page's own ratio (no stretching)
            self.assertAlmostEqual(doc[0].rect.height / doc[0].rect.width, 2560 / 1860, places=2)
            self.assertAlmostEqual(doc[1].rect.height / doc[1].rect.width, 1380 / 952, places=2)
            self.assertAlmostEqual(doc[2].rect.height / doc[2].rect.width, 595 / 842, places=2)

    def test_exif_rotation_is_applied(self):
        p = self.dir / "qcm_1.jpg"
        img = Image.new("RGB", (400, 200), "white")
        exif = Image.Exif()
        exif[0x0112] = 6  # rotate 90° on display
        buf = BytesIO()
        img.save(buf, format="JPEG", exif=exif.tobytes())
        p.write_bytes(buf.getvalue())

        out = upload_file.merge_files_to_pdf([p], "r.pdf")

        with fitz.open(str(out)) as doc:
            self.assertLess(doc[0].rect.width, doc[0].rect.height)  # portrait after rotation

    def test_unreadable_files_only_gives_none(self):
        bad = self.dir / "qcm_1.jpg"
        bad.write_bytes(b"not an image")
        self.assertIsNone(upload_file.merge_files_to_pdf([bad], "n.pdf"))


if __name__ == "__main__":
    unittest.main()
