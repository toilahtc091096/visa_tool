"""Make hk/templates/itinerary.docx (docxtpl) from the sample resources/hongkong/init_5N4D.docx.

Keeps the page, the styles and the look of the sample (Heading 1 title, Strong date line,
"Outbound:" / "Return:" lines, Heading 2 per day, "Label: text" lines) and replaces the
fixed 5-day text with variables filled by hk/itinerary.py:

  title, date_range, outbound, return_flight, days[ {title, lines[ {label, text} ]} ]

Run again only when the sample changes:  .venv/Scripts/python.exe scripts/hk_make_itinerary_template.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "resources" / "hongkong" / "init_5N4D.docx"
OUT = ROOT / "hk" / "templates" / "itinerary.docx"


def _set_runs(p, texts: list[str]) -> None:
    """Keep the first len(texts) runs (their style), put texts in them, drop the other runs."""
    runs = p.runs
    for r, t in zip(runs, texts):
        r.text = t
    for r in runs[len(texts):]:
        r._r.getparent().remove(r._r)


def _tag_paragraph(model, text: str):
    """A copy of model holding only a docxtpl {%p ... %} tag (the paragraph is removed on render)."""
    p = copy.deepcopy(model)
    for r in p.findall("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}r")[1:]:
        p.remove(r)
    p.find(".//{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t").text = text
    return p


def main(src: Path = SRC, out: Path = OUT) -> None:
    doc = Document(str(src))
    ps = doc.paragraphs
    title, dates, outbound, ret, day_head, item = ps[0], ps[1], ps[2], ps[3], ps[4], ps[5]
    if not (day_head.style.name.startswith("Heading 2") and len(item.runs) >= 2 and len(outbound.runs) >= 2):
        raise SystemExit("init_5N4D.docx không còn đúng bố cục (Heading 1, ngày, Outbound, Return, Heading 2, dòng)")

    _set_runs(title, ["HONG KONG ITINERARY: {{ title }}"])
    _set_runs(dates, ["{{ date_range }}"])
    _set_runs(outbound, ["Outbound:", " {{ outbound }}"])
    _set_runs(ret, ["Return:", " {{ return_flight }}"])
    _set_runs(day_head, ["{{ day.title }}"])
    _set_runs(item, ["{{ it.label }}:", " {{ it.text }}"])

    model = item._p
    day_head._p.addprevious(_tag_paragraph(model, "{%p for day in days %}"))
    item._p.addprevious(_tag_paragraph(model, "{%p for it in day.lines %}"))
    end_items = _tag_paragraph(model, "{%p endfor %}")
    end_days = _tag_paragraph(model, "{%p endfor %}")
    item._p.addnext(end_items)
    end_items.addnext(end_days)

    # drop the rest of the sample days (keep the last empty paragraph that holds the section)
    for p in ps[6:]:
        if p.text.strip():
            p._p.getparent().remove(p._p)

    cp = doc.core_properties          # no names of whoever edited the sample
    cp.author = cp.last_modified_by = "visa-tool"
    cp.comments = cp.title = ""
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    print(f"Đã ghi {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else SRC)
