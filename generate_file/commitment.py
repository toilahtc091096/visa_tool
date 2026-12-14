"""Tab "Cam kết" of /web: fill a commitment template (resources/*.docx) and export it to PDF.

TEMPLATES lists, for each template, the fields the web form shows; a field's ``key`` is the
{{ variable }} in the .docx. A new template = the .docx in resources/ + one entry here
(the web page draws the form from this list). {{ chu_ky }} is the signature image.
"region": shown only on the server of that region (REGION in .env); without it, on both.
"weekday": the .docx also has {{ thu_ky }} ("Thứ 3", "Chủ nhật") of the signing date.
"""

from __future__ import annotations

import re
import tempfile
import unicodedata
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
from docx.shared import Cm
from docxtpl import DocxTemplate, InlineImage
from PIL import Image, ImageFilter, ImageOps

from constants import REGION, REGION_SOUTH
from generate_file.docx_to_pdf import convert_docx_to_pdf
from generate_file.signature_fit import fit_signature_to_frame

RESOURCES = Path(__file__).resolve().parent.parent / "resources"
SIGNATURE_CM = (5.5, 2.0)              # width, height on the page
MAX_SIGNATURE_BYTES = 10 * 1024 * 1024
MAX_SIGNATURE_PIXELS = 60_000_000


class CommitmentError(ValueError):
    """Wrong input; the message is shown to the user."""


# type: text | area (long text, one paragraph) | date (dd/mm/yyyy) | select (options)
# upper: written in capitals; optional: may be empty (a dotted line is printed)
_PERSON = [
    {"key": "ho_ten", "label": "Họ tên người cam kết", "type": "text", "upper": True, "placeholder": "vd: NGUYỄN THỊ A"},
    {"key": "so_ho_chieu", "label": "Số hộ chiếu", "type": "text", "upper": True, "placeholder": "vd: E01234567"},
    {"key": "ngay_cap", "label": "Ngày cấp", "type": "date"},
    {"key": "noi_cap", "label": "Nơi cấp", "type": "text", "default": "CỤC QLXNC"},
    {"key": "dia_chi", "label": "Địa chỉ cư trú", "type": "text", "placeholder": "vd: BẮC GIANG"},
    {"key": "dien_thoai", "label": "Điện thoại liên hệ", "type": "text", "placeholder": "vd: 0912345678"},
]
_END = [
    {"key": "noi_dung_them", "label": "Nội dung thêm", "type": "area", "optional": True},
    {"key": "noi_ky", "label": "Nơi ký", "type": "text", "optional": True, "placeholder": "vd: Hà Nội"},
    {"key": "ngay_lam", "label": "Ngày ký", "type": "date", "default": "today"},
]

TEMPLATES: dict[str, dict[str, Any]] = {
    "camketcon": {
        "label": "Cam kết con riêng",
        "file": "camketcon.docx",
        "fields": [
            *_PERSON,
            {"key": "gioi_tinh_con", "label": "Con trai / con gái", "type": "select", "options": ["trai", "gái"], "default": "trai"},
            {"key": "ten_con", "label": "Họ tên con", "type": "text", "placeholder": "vd: Nguyễn Văn B"},
            {"key": "ngay_sinh_con", "label": "Ngày sinh của con", "type": "date"},
            {"key": "so_ho_chieu_con", "label": "Số hộ chiếu của con", "type": "text", "upper": True},
            {"key": "noi_dung", "label": "Nội dung cam kết", "type": "area",
             "default": "Là con riêng của tôi tại Việt Nam, con tôi không mang huyết thống người Trung Quốc."},
            *_END,
        ],
    },
    "donhuyvisa": {
        "label": "Đơn xin huỷ visa",
        "file": "donhuyvisa.docx",
        "fields": [
            *_PERSON,
            {"key": "loai_visa", "label": "Loại visa xin huỷ", "type": "text", "placeholder": "vd: thăm thân Q2"},
            {"key": "so_visa", "label": "Số visa", "type": "text", "upper": True, "placeholder": "vd: AH123456"},
            {"key": "han_visa", "label": "Visa còn hạn đến ngày", "type": "date"},
            {"key": "ly_do", "label": "Lý do huỷ (Tôi xin hủy do …)", "type": "area",
             "default": "công việc cá nhân, để thuận lợi quá trình xuất nhập cảnh với kế hoạch của tôi."},
            *_END,
        ],
    },
    "camketmiennam": {
        "label": "Cam kết dẫn con đi du lịch (miền Nam)",
        "file": "camketmiennam.docx",
        "region": REGION_SOUTH,
        "weekday": True,
        "fields": [
            {"key": "ho_ten", "label": "Họ tên bố / mẹ", "type": "text", "upper": True, "placeholder": "vd: NGUYỄN THỊ A"},
            {"key": "ngay_sinh", "label": "Ngày sinh của bố / mẹ", "type": "date"},
            {"key": "so_ho_chieu", "label": "Số hộ chiếu của bố / mẹ", "type": "text", "upper": True, "placeholder": "vd: P01234567"},
            {"key": "quan_he", "label": "Là … của cháu", "type": "select", "options": ["mẹ", "bố"], "default": "mẹ"},
            {"key": "ten_con", "label": "Họ tên con", "type": "text", "upper": True, "placeholder": "vd: NGUYỄN VĂN B"},
            {"key": "ngay_sinh_con", "label": "Ngày sinh của con", "type": "date"},
            {"key": "so_ho_chieu_con", "label": "Số hộ chiếu của con", "type": "text", "upper": True},
            {"key": "visa_xin", "label": "Loại visa đang xin", "type": "text", "upper": True, "default": "L"},
            {"key": "ngay_lam", "label": "Ngày ký", "type": "date", "default": "today"},
        ],
    },
}

_WEEKDAYS = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]


def _available(template: str, region: str | None = None) -> bool:
    t = TEMPLATES.get(template)
    return bool(t) and t.get("region", region or REGION) == (region or REGION)


def form_spec(today: date | None = None, region: str | None = None) -> list[dict[str, Any]]:
    """The templates of this region and their fields for the web form (default "today" -> today's date)."""
    now = (today or date.today()).strftime("%d/%m/%Y")
    return [
        {"key": key, "label": t["label"],
         "fields": [{**f, "default": now if f.get("default") == "today" else f.get("default", "")} for f in t["fields"]]}
        for key, t in TEMPLATES.items() if _available(key, region)
    ]


def _parse_date(label: str, value: str) -> date:
    text = re.sub(r"^(\d{2})(\d{2})(\d{4})$", r"\1/\2/\3", value)
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise CommitmentError(f"{label}: ngày không hợp lệ ({value}), nhập dạng dd/mm/yyyy")


def build_context(template: str, values: dict[str, Any], region: str | None = None) -> dict[str, str]:
    """Checked values for the .docx (without the signature). CommitmentError when something is wrong."""
    if not _available(template, region):
        raise CommitmentError("Mẫu không hợp lệ")
    ctx: dict[str, str] = {}
    missing = []
    for f in TEMPLATES[template]["fields"]:
        value = " ".join(str(values.get(f["key"]) or "").split())
        if len(value) > 600:
            raise CommitmentError(f"{f['label']}: quá dài (tối đa 600 ký tự)")
        if not value:
            if not f.get("optional"):
                missing.append(f["label"])
        elif f["type"] == "date":
            value = _parse_date(f["label"], value).strftime("%d/%m/%Y")
        elif f["type"] == "select" and value not in f["options"]:
            raise CommitmentError(f"{f['label']}: giá trị không hợp lệ")
        elif f.get("upper"):
            value = value.upper()
        ctx[f["key"]] = value
    if missing:
        raise CommitmentError("Chưa điền: " + ", ".join(missing))
    signed = ctx.pop("ngay_lam")
    ctx["ngay_ky"], ctx["thang_ky"], ctx["nam_ky"] = signed.split("/")
    if TEMPLATES[template].get("weekday"):
        ctx["thu_ky"] = _WEEKDAYS[datetime.strptime(signed, "%d/%m/%Y").weekday()]
    if "noi_ky" in ctx:
        ctx["noi_ky"] = ctx["noi_ky"] or "………….."
    return ctx


def clean_signature(data: bytes) -> bytes:
    """PNG of the signature for the page: grey / uneven paper of a phone photo made white,
    cropped to the ink, transparent background, SIGNATURE_CM shape."""
    if len(data) > MAX_SIGNATURE_BYTES:
        raise CommitmentError(f"Ảnh chữ ký lớn hơn {MAX_SIGNATURE_BYTES // 1048576} MB")
    try:
        img = Image.open(BytesIO(data))
        if img.width * img.height > MAX_SIGNATURE_PIXELS:
            raise CommitmentError("Ảnh chữ ký quá lớn, hãy thu nhỏ rồi tải lại")
        img = ImageOps.exif_transpose(img).convert("RGBA")
    except CommitmentError:
        raise
    except Exception as exc:
        raise CommitmentError("Không đọc được ảnh chữ ký, hãy dùng ảnh JPG hoặc PNG") from exc
    img.thumbnail((1600, 1600))
    paper = Image.new("RGBA", img.size, (255, 255, 255, 255))
    rgb = Image.alpha_composite(paper, img).convert("RGB")
    # the paper around each point = brightest nearby value; dividing by it removes shadows
    small = rgb.resize((max(1, rgb.width // 8), max(1, rgb.height // 8)), Image.Resampling.BOX)
    light = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6)).resize(rgb.size)
    ink, back = np.asarray(rgb, dtype=np.float32), np.maximum(np.asarray(light, dtype=np.float32), 1)
    # 255 * ink / paper, +8% so that paper grain is white too
    flat = np.clip(275 * ink / back, 0, 255).astype(np.uint8)
    out = BytesIO()
    Image.fromarray(flat).save(out, format="PNG")
    return fit_signature_to_frame(out.getvalue(), SIGNATURE_CM[0] / SIGNATURE_CM[1])


def _blank_signature() -> bytes:
    """Nothing uploaded: the same room on the page, to sign by hand."""
    out = BytesIO()
    Image.new("RGBA", (55, 20), (255, 255, 255, 0)).save(out, format="PNG")
    return out.getvalue()


def pdf_name(template: str, ho_ten: str) -> str:
    """ASCII file name: camketcon_VI-THI-A.pdf"""
    text = unicodedata.normalize("NFD", ho_ten.replace("Đ", "D").replace("đ", "d"))
    text = re.sub(r"[^A-Za-z0-9]+", "-", text.encode("ascii", "ignore").decode()).strip("-")
    return f"{template}_{text}.pdf" if text else f"{template}.pdf"


def render_docx(template: str, values: dict[str, Any], signature: bytes | None, out: Path) -> dict[str, str]:
    """Write the filled .docx; returns the values used."""
    ctx = build_context(template, values)
    png = clean_signature(signature) if signature else _blank_signature()
    doc = DocxTemplate(str(RESOURCES / TEMPLATES[template]["file"]))
    picture = InlineImage(doc, BytesIO(png), width=Cm(SIGNATURE_CM[0]), height=Cm(SIGNATURE_CM[1]))
    doc.render({**ctx, "chu_ky": picture}, autoescape=True)
    doc.save(str(out))
    return ctx


def create_pdf(template: str, values: dict[str, Any], signature: bytes | None = None) -> tuple[str, bytes]:
    """(file name, PDF bytes). Nothing is kept on disk."""
    with tempfile.TemporaryDirectory(prefix="commitment_") as tmp:
        docx, pdf = Path(tmp) / "commitment.docx", Path(tmp) / "commitment.pdf"
        ctx = render_docx(template, values, signature, docx)
        convert_docx_to_pdf(str(docx), str(pdf))
        return pdf_name(template, ctx["ho_ten"]), pdf.read_bytes()
