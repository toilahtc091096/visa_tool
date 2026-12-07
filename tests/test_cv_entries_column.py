"""cv_nam_tai.docx: the 入境/次数 column shows only for 2 entries (D) or multiple (M)."""
import sys
import unittest
from pathlib import Path

from docx.oxml.ns import qn
from docxtpl import DocxTemplate

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from generate_file.cv_info import drop_entries_column  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent.parent / "resources" / "cv_nam_tai.docx"


def _render(entries: str):
    doc = DocxTemplate(str(TEMPLATE))
    doc.render({
        "passengers": [{"name": "A", "sex": "M", "birth_date_dd_mm_yyyy": "01/01/1990", "passportNo": "C1"}],
        "visa_type_first": "L",
        "entry_type_cn": {"S": "一次", "D": "二次", "M": "多次"}.get(entries, "一次"),
    })
    if entries not in ("D", "M"):
        drop_entries_column(doc.docx)
    table = doc.docx.tables[0]
    grid = [int(c.get(qn("w:w"))) for c in table._tbl.tblGrid.findall(qn("w:gridCol"))]
    return [[c.text for c in r.cells] for r in table.rows], grid


class EntriesColumnTest(unittest.TestCase):
    def test_one_entry_hides_the_column(self):
        full_rows, full_grid = _render("M")
        for entries in ("S", ""):
            rows, grid = _render(entries)
            self.assertEqual(len(rows[0]), 5)
            self.assertNotIn("入境", "".join(rows[0]))
            self.assertEqual(rows[1][-1], "L")  # visa type is now the last column
            self.assertAlmostEqual(sum(grid), sum(full_grid), delta=5)  # table keeps its width

    def test_two_or_more_entries_keep_the_column(self):
        for entries, text in (("D", "二次"), ("M", "多次")):
            rows, _ = _render(entries)
            self.assertEqual(len(rows[0]), 6)
            self.assertIn("入境", rows[0][-1])
            self.assertEqual(rows[1][-1], text)


if __name__ == "__main__":
    unittest.main()
