"""cv_nam_tai.docx: no 入境/次数 column; the 签证类别 cell gets a second line
(months + entries, e.g. 6T2L / 1NNL) for 2 entries (D) or multiple entries (M)."""
import sys
import unittest
from pathlib import Path

from docxtpl import DocxTemplate

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from generate_file.cv_info import visa_validity_label  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent.parent / "resources" / "cv_nam_tai.docx"


def _render(months, entries: str):
    doc = DocxTemplate(str(TEMPLATE))
    doc.render({
        "passengers": [{"name": "A", "sex": "M", "birth_date_dd_mm_yyyy": "01/01/1990", "passportNo": "C1"}],
        "visa_type_first": "L",
        "visa_validity_label": visa_validity_label(months, entries),
    })
    table = doc.docx.tables[0]
    return [[c.text for c in r.cells] for r in table.rows]


class VisaValidityLabelTest(unittest.TestCase):
    def test_label(self):
        cases = [
            (3, "S", ""), (6, "S", ""), (12, "", ""), (None, "M", ""), ("", "D", ""),
            (6, "D", "6T2L"), (3, "M", "3TNL"), (12, "M", "1NNL"), ("12", "d", "1N2L"),
            (24, "M", "2NNL"), (6, "M", "6TNL"),
        ]
        for months, entries, expected in cases:
            self.assertEqual(visa_validity_label(months, entries), expected, (months, entries))


class TemplateTest(unittest.TestCase):
    def test_no_entries_column(self):
        rows = _render(6, "M")
        self.assertEqual(len(rows[0]), 5)
        self.assertNotIn("入境", "".join(rows[0]))

    def test_one_entry_shows_only_visa_type(self):
        self.assertEqual(_render(3, "S")[1][-1], "L")

    def test_two_or_more_entries_add_a_line(self):
        self.assertEqual(_render(6, "D")[1][-1], "L\n6T2L")
        self.assertEqual(_render(12, "M")[1][-1], "L\n1NNL")


if __name__ == "__main__":
    unittest.main()
