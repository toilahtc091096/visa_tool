from pathlib import Path
from docx import Document
from docx.shared import Pt

path = Path("resources/hongkong/ht_hk.docx")
stage = path.with_name("ht_hk.phone-stage.docx")
doc = Document(path)
for p in doc.paragraphs:
    if p.text.startswith("Khách :"):
        p.text = "SĐT khách : {{guest_phone}}"
        for run in p.runs:
            run.font.size = Pt(6)
            run.bold = True
        break
doc.save(stage)
path.write_bytes(stage.read_bytes())
stage.unlink(missing_ok=True)
