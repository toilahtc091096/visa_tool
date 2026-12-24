from __future__ import annotations

import re
import zipfile
from datetime import date, datetime
from pathlib import Path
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
    # The legacy hotel template uses curly quotes in its join filter; fix a temporary copy.
    normalized = output_dir / f".{output_name}_template.docx"
    source = template
    if template.name == "ht_hk.docx":
        textbox_values = {
            "{{guest_phone}}": context.get("guest_phone", ""),
            "{{hotel_name}}": context.get("hotel_name", ""),
            "{{hotel_name_cn}}": context.get("hotel_name_cn", ""),
            "{{hotel_address}}": context.get("hotel_address", ""),
            "{{address_contact}}": context.get("address_contact", ""),
            "{{rooms}}": str((len(context.get("names", [])) + 1) // 2),
            "{{beds}}": str(context.get("extra_beds", 0)),
            "{{adults}}": str(len(context.get("names", []))),
            "{{children}}": str(context.get("number_of_children", 0)),
            "{{room_type}}": context.get("room_type", ""),
            "{{promo}}": context.get("promo", ""),
        }
        with zipfile.ZipFile(template) as source_zip, zipfile.ZipFile(normalized, "w", zipfile.ZIP_DEFLATED) as target_zip:
            for item in source_zip.infolist():
                data = source_zip.read(item.filename)
                if item.filename == "word/document.xml":
                    root = etree.fromstring(data)
                    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                    for paragraph in root.xpath(".//w:txbxContent//w:p", namespaces=ns):
                        text = "".join(paragraph.xpath(".//w:t/text()", namespaces=ns)).strip()
                        if not text or "agoda" in text.lower():
                            continue
                        value = textbox_values.get(text, "")
                        nodes = paragraph.xpath(".//w:t", namespaces=ns)
                        if nodes:
                            nodes[0].text = value
                            for node in nodes[1:]:
                                node.text = ""
                    data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
                    data = data.decode("utf-8").replace("join(\u2018,\u2019)", "join(',')").encode("utf-8")
                target_zip.writestr(item, data)
        source = normalized
    try:
        doc = DocxTemplate(str(source))
        doc.render(context, jinja_env=jinja_env)
        doc.save(str(docx_path))
        convert_docx_to_pdf(str(docx_path), str(pdf_path))
    finally:
        docx_path.unlink(missing_ok=True)
        normalized.unlink(missing_ok=True)
    return pdf_path
