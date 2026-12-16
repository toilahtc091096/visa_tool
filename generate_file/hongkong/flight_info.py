from __future__ import annotations

from pathlib import Path
from typing import Any

from generate_file.hongkong._common import TEMPLATES, parse_flight, render_pdf


def render_flight_ticket_output_pdf(payload: dict[str, Any], output_dir: str | Path) -> str:
    """Render the HK ticket template using the trip and applicant data from /run-hk."""
    arrival = parse_flight(payload.get("flight_arr", ""))
    departure = parse_flight(payload.get("flight_dep", ""))
    names = [str(name).strip().upper() for name in payload.get("names", []) if str(name).strip()]
    if not names:
        raise ValueError("Thiếu tên hành khách cho vé Hồng Kông")
    context = {
        "names": names,
        "arrvied_city": "HONG KONG",
        "arrive_day": arrival["date"].day,
        "arrive_month_MMM": arrival["date"].strftime("%b").upper(),
        "arrive_year_yyyy": arrival["date"].year,
        "arrive_day_name": arrival["date"].strftime("%A").upper(),
        "arrive_flight_number": arrival["number"],
        "arrived_iata_code": arrival["route"][1] or "HKG",
        "departure_day": departure["date"].day,
        "departure_month_MMM": departure["date"].strftime("%b").upper(),
        "departure_year_yyyy": departure["date"].year,
        "departure_day_name": departure["date"].strftime("%A").upper(),
        "departure_flight_number": departure["number"],
        "departure_iata_code": departure["route"][0] or "HKG",
    }
    return str(render_pdf(TEMPLATES / "fl_hk.docx", context, Path(output_dir), "fl_hk"))
