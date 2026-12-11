"""CV.docx / CV_phong.docx / CV_227.docx: 入境次数 ( ) 次 shows 1 / 2 / 多 (entry_type_show).
Commit 12a13dd dropped the variable while changing cv_nam_tai; these templates still use it."""
import sys
import unittest
from pathlib import Path

from docxtpl import DocxTemplate

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from generate_file.cv_info import entry_type_show  # noqa: E402

RES = Path(__file__).resolve().parent.parent / "resources"


def _entries_line(template: str, entries: str) -> str:
    doc = DocxTemplate(str(RES / template))
    doc.render({
        "passengers": [{"name": "A", "sex": "M", "nationality": "Viet Nam", "passportNo": "E1",
                        "birth_date_dd_mm_yyyy": "20.09.1988", "expired_day_dd_mm_yyyy": "24.01.2034"}],
        "visa_type_first": "M", "visa_type_number": "30",
        "entry_type_show": entry_type_show(entries),
    })
    body = doc.docx.element.body
    text = "".join(t.text or "" for t in body.iter() if t.tag.endswith("}t"))
    i = text.find("入境次数")
    return text[i:i + 15]


class EntryTypeShowTest(unittest.TestCase):
    def test_mapping(self):
        for entries, want in (("S", "1"), ("D", "2"), ("M", "多"), ("m", "多"), ("", "1"), (None, "1")):
            self.assertEqual(entry_type_show(entries), want, entries)

    def test_templates_show_entries(self):
        for template in ("CV_phong.docx", "CV.docx", "CV_227.docx"):
            for entries, want in (("S", "1"), ("D", "2"), ("M", "多")):
                line = _entries_line(template, entries)
                self.assertIn(want, line, f"{template} {entries}: {line!r}")



class CvPhongColumnsTest(unittest.TestCase):
    def test_values_under_their_headers(self):
        doc = DocxTemplate(str(RES / "CV_phong.docx"))
        doc.render({"passengers": [{"name": "PHAM HUY TRONG", "sex": "M", "nationality": "Viet Nam",
                                    "passportNo": "E01326378", "birth_date_dd_mm_yyyy": "20.09.1988",
                                    "expired_day_dd_mm_yyyy": "24.01.2034"}],
                    "entry_type_show": "1"})
        rows = [[c.text.strip() for c in r.cells] for r in doc.docx.tables[0].rows]
        got = dict(zip(rows[0], rows[1]))
        self.assertEqual(got["国籍"], "Viet Nam")
        self.assertEqual(got["护照号码"], "E01326378")
        self.assertEqual(got["出生日期"], "20.09.1988")
        self.assertEqual(got["有效期"], "24.01.2034")


if __name__ == "__main__":
    unittest.main()
