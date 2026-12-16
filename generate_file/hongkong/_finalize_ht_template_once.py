from pathlib import Path
from docx import Document
from docx.shared import Pt

path = Path("resources/hongkong/ht_hk.docx")
stage = path.with_name("ht_hk.final-stage.docx")
doc = Document(path)
remove = []
for p in doc.paragraphs:
    if p.text.startswith("Client :"):
        p.text = "Client :\t{{client}}"
        for run in p.runs:
            run.font.size = Pt(7)
            run.bold = True
    elif "Property Contact Number" in p.text or "Số điện thoại khách sạn" in p.text:
        remove.append(p)
for p in remove:
    p._p.getparent().remove(p._p)
doc.save(stage)
path.write_bytes(stage.read_bytes())
stage.unlink(missing_ok=True)
