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
        if template.name == "hk_hotel_template.docx":
            _paint_hk_hotel_lower_block(pdf_path, context, template)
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
                data = etree.tostring(
                    root, xml_declaration=True, encoding="UTF-8", standalone=True
                )
            target_zip.writestr(item, data)
    try:
        os.replace(rewritten, docx_path)
    finally:
        rewritten.unlink(missing_ok=True)


def _normalize_pdf_pages_to_a4(pdf_path: Path) -> None:
    """Put every Hong Kong output page on A4 while preserving its full layout."""
    target_width, target_height = 595.32, 841.92
    source = fitz.open(pdf_path)
    if all(
        abs(page.rect.width - target_width) < 0.01
        and abs(page.rect.height - target_height) < 0.01
        for page in source
    ):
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


def _paint_hk_hotel_lower_block(
    pdf_path: Path,
    context: dict[str, Any],
    template_path: Path,
) -> None:
    """Repaint the lower booking block to keep Word layout drift out of the PDF."""
    fixed_path = pdf_path.with_name(f".{pdf_path.stem}_lower_block.pdf")
    doc = fitz.open(pdf_path)
    font_path = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf"
    bold_path = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arialbd.ttf"
    try:
        page = doc[0]
        page.insert_font(
            fontname="ArialLocal",
            fontfile=str(font_path) if font_path.is_file() else None,
        )
        page.insert_font(
            fontname="ArialBoldLocal",
            fontfile=str(bold_path) if bold_path.is_file() else None,
        )
        font = "ArialLocal"
        bold = "ArialBoldLocal"
        black = (0, 0, 0)
        red = (0.78, 0, 0)
        grey = (0.86, 0.86, 0.86)
        border = (0.82, 0.82, 0.82)
        muted = (0.5, 0.5, 0.5)

        # Clear the unstable Word-flow area, keeping the signature image on the right.
        page.draw_rect(
            fitz.Rect(38, 300, 559, 584), color=(1, 1, 1), fill=(1, 1, 1), overlay=True
        )

        page.draw_rect(
            fitz.Rect(43, 303, 559, 344), color=None, fill=grey, overlay=True
        )
        page.insert_textbox(
            fitz.Rect(47, 309, 552, 340),
            str(context.get("cancellation_vi", "")),
            fontsize=5.4,
            fontname=font,
            color=black,
            align=fitz.TEXT_ALIGN_LEFT,
            overlay=True,
        )

        page.draw_rect(
            fitz.Rect(43, 347, 559, 365), color=None, fill=grey, overlay=True
        )
        page.insert_text(
            (47, 359),
            f"Bao gồm các quyền lợi {context.get('benefits', '')}",
            fontsize=6.2,
            fontname=font,
            color=black,
            overlay=True,
        )

        page.draw_rect(
            fitz.Rect(43, 368, 559, 490),
            color=border,
            fill=(1, 1, 1),
            width=1.2,
            overlay=True,
        )

        page.insert_text(
            (50, 388),
            "Arrival :",
            fontsize=6.0,
            fontname=bold,
            color=black,
            overlay=True,
        )
        page.insert_text(
            (50, 398),
            "Ngày Đến :",
            fontsize=5.0,
            fontname=bold,
            color=black,
            overlay=True,
        )
        page.draw_rect(
            fitz.Rect(88, 377, 218, 396), color=None, fill=grey, overlay=True
        )
        page.insert_textbox(
            fitz.Rect(88, 381, 218, 394),
            str(context.get("arrival_text", "")),
            fontsize=6.0,
            fontname=bold,
            color=black,
            align=fitz.TEXT_ALIGN_CENTER,
            overlay=True,
        )

        page.insert_text(
            (230, 388),
            "Departure :",
            fontsize=6.0,
            fontname=bold,
            color=black,
            overlay=True,
        )
        page.insert_text(
            (230, 398),
            "Ngày Đi :",
            fontsize=5.0,
            fontname=bold,
            color=black,
            overlay=True,
        )
        page.draw_rect(
            fitz.Rect(294, 377, 423, 396), color=None, fill=grey, overlay=True
        )
        page.insert_textbox(
            fitz.Rect(294, 381, 423, 394),
            str(context.get("departure_text", "")),
            fontsize=6.0,
            fontname=bold,
            color=black,
            align=fitz.TEXT_ALIGN_CENTER,
            overlay=True,
        )

        page.draw_rect(
            fitz.Rect(50, 407, 218, 420), color=None, fill=grey, overlay=True
        )
        page.draw_rect(
            fitz.Rect(241, 407, 378, 420), color=None, fill=grey, overlay=True
        )
        page.insert_text(
            (53, 417),
            f"Phương Thức Thanh Toán : {context.get('card_type', '')}",
            fontsize=5.2,
            fontname=font,
            color=muted,
            overlay=True,
        )
        page.insert_text(
            (244, 417),
            f"Số Thẻ : XXXX-XXXX-XXXX-{context.get('card_last4', '')}",
            fontsize=5.2,
            fontname=font,
            color=muted,
            overlay=True,
        )

        page.insert_text(
            (50, 432),
            "Booked And Payable Through :",
            fontsize=6.0,
            fontname=bold,
            color=black,
            overlay=True,
        )
        page.insert_text(
            (50, 441),
            "Đặt và thanh toán qua:",
            fontsize=5.0,
            fontname=bold,
            color=black,
            overlay=True,
        )
        page.draw_rect(
            fitz.Rect(50, 447, 423, 486), color=None, fill=grey, overlay=True
        )
        page.insert_text(
            (63, 457),
            "Agoda Company Pte. Ltd.",
            fontsize=5.7,
            fontname=font,
            color=black,
            overlay=True,
        )
        page.insert_text(
            (63, 467),
            "36 Robinson Road, City House #20-01, Singapore 068877",
            fontsize=5.2,
            fontname=font,
            color=black,
            overlay=True,
        )
        page.insert_text(
            (63, 477),
            "Note to property:",
            fontsize=5.2,
            fontname=bold,
            color=red,
            overlay=True,
        )
        page.insert_text(
            (109, 477),
            "Reservation was made under Booking.com booking ID: 6468033907",
            fontsize=5.2,
            fontname=font,
            color=black,
            overlay=True,
        )

        # Extract the exact image linked to Word object "Image 31".
        # Do not guess by filename, dimensions, or image order: those can select
        # the Agoda logo when a template is revised.
        from lxml import etree

        signature = None
        ns = {
            "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
            "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
            "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
            "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
        }
        rel_ns = {
            "rel": "http://schemas.openxmlformats.org/package/2006/relationships"
        }

        with zipfile.ZipFile(template_path) as source_zip:
            document_root = etree.fromstring(source_zip.read("word/document.xml"))
            rels_root = etree.fromstring(
                source_zip.read("word/_rels/document.xml.rels")
            )
            relationships = {
                rel.get("Id"): rel.get("Target")
                for rel in rels_root.xpath(".//rel:Relationship", namespaces=rel_ns)
            }

            image31 = document_root.xpath(
                ".//wp:docPr[@name='Image 31']", namespaces=ns
            )
            if not image31:
                raise RuntimeError(
                    f"Không tìm thấy đối tượng Image 31 trong template: {template_path.name}. "
                    "Dừng xuất PDF để không lấy nhầm logo."
                )

            picture = image31[0]
            while picture is not None and not picture.xpath(".//a:blip", namespaces=ns):
                picture = picture.getparent()
            if picture is None:
                raise RuntimeError(
                    "Image 31 không có liên kết ảnh hợp lệ trong DOCX."
                )

            embeds = picture.xpath(".//a:blip/@r:embed", namespaces=ns)
            if not embeds:
                raise RuntimeError(
                    "Không tìm thấy relationship ảnh của Image 31 trong DOCX."
                )

            media_target = relationships.get(embeds[0])
            if not media_target:
                raise RuntimeError(
                    f"Relationship {embeds[0]} của Image 31 không tồn tại."
                )

            media_path = (
                media_target.lstrip("/")
                if media_target.startswith("/")
                else f"word/{media_target}"
            )
            try:
                signature = source_zip.read(media_path)
            except KeyError as exc:
                raise RuntimeError(
                    f"Không đọc được ảnh chữ ký của Image 31: {media_path}"
                ) from exc

        signature_box = fitz.Rect(432, 396, 555, 480)
        signature_box = fitz.Rect(432, 396, 555, 480)
        page.draw_rect(
            signature_box, color=border, fill=(1, 1, 1), width=0.6, overlay=True
        )
        page.insert_image(
            fitz.Rect(436, 400, 551, 476),
            stream=signature,
            keep_proportion=True,
            overlay=True,
        )

        page.insert_text(
            (43, 506),
            "Remarks :",
            fontsize=7.0,
            fontname=bold,
            color=black,
            overlay=True,
        )
        page.insert_textbox(
            fitz.Rect(43, 518, 555, 552),
            str(context.get("payment_statement_vi", "")),
            fontsize=5.8,
            fontname=font,
            color=black,
            align=fitz.TEXT_ALIGN_LEFT,
            overlay=True,
        )
        page.insert_text(
            (43, 556),
            f"Danh sách khách: {context.get('client', '')}",
            fontsize=6.4,
            fontname=bold,
            color=black,
            overlay=True,
        )
        page.insert_textbox(
            fitz.Rect(43, 566, 555, 584),
            str(context.get("special_requests_vi", "")),
            fontsize=5.6,
            fontname=font,
            color=black,
            align=fitz.TEXT_ALIGN_LEFT,
            overlay=True,
        )
        doc.save(fixed_path, garbage=3, deflate=True)
    finally:
        doc.close()
    os.replace(fixed_path, pdf_path)
