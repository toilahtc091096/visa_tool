from os import name

from docxtpl import DocxTemplate
from datetime import date, timedelta
from pathlib import Path
from typing import Any
import re
from generate_file.docx_to_pdf import convert_docx_to_pdf
from generate_file.path_utils import passport_data_dir


def _normalize_passengers(value: Any) -> list[dict[str, Any]]:
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        return []
    result: list[dict[str, Any]] = []
    for item in value:
        if isinstance(item, dict):
            result.append(
                {
                    "name": item.get("name", ""),
                    "sex": item.get("sex", ""),
                    "nationality": item.get("nationality", ""),
                    "passportNo": item.get("passportNo", ""),
                    "birth_date_dd_mm_yyyy": item.get("birth_date_dd_mm_yyyy", ""),
                    "expired_day_dd_mm_yyyy": item.get("expired_day_dd_mm_yyyy", ""),
                }
            )
    return result


def _remove_if_exists(path: Path) -> None:
    if path.exists():
        path.unlink()


def visa_validity_label(apply_visa_validity: Any, entries_type: str) -> str:
    """Second line of the 签证类别 column (cv_nam_tai.docx) for 2 / multiple entries:
    months + entries, e.g. 6 months D -> "6T2L", 12 months M -> "1NNL" (1 năm nhiều lần).
    Empty for 1 entry (S) or no valid number of months."""
    entries = {"D": "2L", "M": "NL"}.get(str(entries_type or "").strip().upper())
    try:
        months = int(str(apply_visa_validity).strip())
    except (TypeError, ValueError):
        return ""
    if not entries or months <= 0:
        return ""
    period = f"{months // 12}N" if months % 12 == 0 else f"{months}T"
    return period + entries


def entry_type_show(entries_type: str) -> str:
    """入境次数 ( ) 次 in CV.docx / CV_phong.docx / CV_227.docx: S -> 1, D -> 2, M -> 多
    (empty or unknown -> 1). cv_nam_tai.docx does not use it."""
    return {"S": "1", "D": "2", "M": "多"}.get(str(entries_type or "").strip().upper(), "1")


async def render_docx_template_output_pdf(
    payload: dict[str, Any],
    output_path: str = "",
    passport_number: str = "",
) -> str:
    """
    Render a DOCX template with docxtpl asynchronously.

    Args:
        file_name: Path to input .docx template
        first: Value for template variable {{ first }}
        output_file: Path to save output. If None, appends _done before .docx

    Returns:
        Path to saved output file
    """
    file_name: str = payload.get("file_name")
    name: str = payload.get("names", "")
    extra_passengers = _normalize_passengers(payload.get("passengers", []))

    templates_base = Path(__file__).resolve().parent / ".." / "resources"
    output_base = passport_data_dir(passport_number)
    src = (templates_base / file_name).resolve()
    out_dir = (output_base / output_path).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if not src.exists():
        raise FileNotFoundError(f"Docx not found: {src}")

    if src.suffix.lower() != ".docx":
        raise ValueError(f"Not a .docx file: {src}")
    if isinstance(name, list):
        name = "_".join(name)
    validity_label = visa_validity_label(
        payload.get("apply_visa_validity"), payload.get("entries_type", "")
    )

    name = f"{name}"
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")

    out = out_dir / (Path(file_name).stem + ".docx")
    doc = DocxTemplate(str(src))
    doc.render(
        {
            "passengers": [
                {
                    "name": name.strip("_"),
                    "sex": payload.get("sex"),
                    "nationality": payload.get("nationality"),
                    "passportNo": payload.get("passportNo"),
                    "birth_date_dd_mm_yyyy": payload.get("birth_date_dd_mm_yyyy"),
                    "expired_day_dd_mm_yyyy": payload.get("expired_day_dd_mm_yyyy"),
                },
                *extra_passengers,
            ],
            "visa_type_first": payload.get("visa_type_first"),
            "visa_type_number": payload.get("visa_type_number"),
            "submit_year_yyyy": payload.get("submit_year_yyyy"),
            "submit_month_mm": payload.get("submit_month_mm"),
            "submit_day_dd": payload.get("submit_day_dd"),
            "visa_validity_label": validity_label,
            "entry_type_show": entry_type_show(payload.get("entries_type", "")),
        }
    )

    _remove_if_exists(out)
    doc.save(str(out))
    safe = safe or "NONAME"

    pdf_out = out.with_name(f"{out.stem}_{safe}.pdf")

    convert_docx_to_pdf(str(out), str(pdf_out))
    out.unlink()  # same as os.remove(out)
    return str(pdf_out)  # return PDF, not DOCX
