from __future__ import annotations

import os
import re
import zipfile
from datetime import date, datetime
from pathlib import Path
import fitz
from typing import Any

from docxtpl import DocxTemplate
from lxml import etree
from jinja2 import Environment

from generate_file.docx_to_pdf import convert_docx_to_pdf

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "resources" / "hongkong"


def parse_flight(value: str) -> dict[str, Any]:
    """Parse the case-builder format: 9G530 01/03/2027 08:55 HAN-HKG 11:55."""
    text = (value or "").upper().strip()
    match = re.search(r"^(\S+)\s+(\d{2}/\d{2}/\d{4})", text)
    if not match:
        raise ValueError(f"Thông tin chuyến bay không hợp lệ: {value!r}")
    day = datetime.strptime(match.group(2), "%d/%m/%Y").date()
    route = re.search(r"\b([A-Z]{3})-([A-Z]{3})\b", text)
    flight_code = match.group(1)
    times = re.findall(r"\b\d{1,2}:\d{2}\b", text)
    carrier = re.match(r"^([A-Z0-9]*?)(\d+)$", flight_code)
    number = carrier.group(2) if carrier else flight_code  # 9G530 -> 530
    return {
        "code": flight_code,
        "number": number,
        "carrier_code": carrier.group(1) if carrier else "",
        "date": day,
        "route": route.groups() if route else ("", ""),
        "departure_time": times[0] if times else "",
        "arrival_time": times[1] if len(times) > 1 else "",
    }


def render_pdf(
    template: Path,
    context: dict[str, Any],
    output_dir: Path,
    output_name: str,
    jinja_env: Environment | None = None,
) -> Path:
    template = template.resolve()
    if TEMPLATES.resolve() not in template.parents:
        raise ValueError("Template phải nằm trong resources/hongkong")
    if not template.is_file() or template.suffix.lower() != ".docx":
        raise FileNotFoundError(f"Không tìm thấy template DOCX: {template}")
    output_dir.mkdir(parents=True, exist_ok=True)
    docx_path = output_dir / f"{output_name}.docx"
    pdf_path = output_dir / f"{output_name}.pdf"
    try:
        doc = DocxTemplate(str(template))
        doc.render(context, jinja_env=jinja_env)
        doc.save(str(docx_path))
        if template.name == "hk_hotel_template.docx":
            _render_textbox_placeholders(docx_path, context)
        convert_docx_to_pdf(str(docx_path), str(pdf_path))
        _normalize_pdf_pages_to_a4(pdf_path)
    finally:
        docx_path.unlink(missing_ok=True)
    return pdf_path


def _render_textbox_placeholders(
    docx_path: Path,
    context: dict[str, Any],
) -> None:
    """Render Jinja fields inside Word text boxes, which docxtpl skips."""
    # XML serialization escapes the rendered text itself, so disable HTML
    # escaping here to avoid displaying entities such as ``&amp;`` in Word.
    env = Environment(autoescape=False)
    rewritten = docx_path.with_name(f".{docx_path.stem}_textboxes.docx")
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(docx_path) as source_zip, zipfile.ZipFile(
        rewritten, "w", zipfile.ZIP_DEFLATED
    ) as target_zip:
        for item in source_zip.infolist():
            data = source_zip.read(item.filename)
            if item.filename == "word/document.xml":
                root = etree.fromstring(data)
                for paragraph in root.xpath(".//w:txbxContent//w:p", namespaces=ns):
                    nodes = paragraph.xpath(".//w:t", namespaces=ns)
                    text = "".join(node.text or "" for node in nodes)
                    if "{{" not in text or "agoda" in text.lower():
                        continue
                    nodes[0].text = env.from_string(text).render(context)
                    for node in nodes[1:]:
                        node.text = ""
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            target_zip.writestr(item, data)
    try:
        os.replace(rewritten, docx_path)
    finally:
        rewritten.unlink(missing_ok=True)


def _normalize_pdf_pages_to_a4(pdf_path: Path) -> None:
    """Put every Hong Kong output page on A4 while preserving its full layout."""
    target_width, target_height = 595.32, 841.92
    source = fitz.open(pdf_path)
    if all(abs(page.rect.width - target_width) < 0.01 and abs(page.rect.height - target_height) < 0.01
           for page in source):
        source.close()
        return

    normalized_path = pdf_path.with_name(f".{pdf_path.stem}_a4.pdf")
    output = fitz.open()
    try:
        for index in range(len(source)):
            target = output.new_page(width=target_width, height=target_height)
            target.show_pdf_page(target.rect, source, index, keep_proportion=True)
        output.save(normalized_path, garbage=3, deflate=True)
    finally:
        output.close()
        source.close()
    os.replace(normalized_path, pdf_path)
