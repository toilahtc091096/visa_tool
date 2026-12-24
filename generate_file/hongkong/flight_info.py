from __future__ import annotations

from random import choice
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
    booking_id = "".join(choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") for _ in range(6))
    carrier_names = {"VN": "Vietnam Airlines", "9G": "Sun PhuQuoc Airways"}
    context = {
        "names": names,
        "booking_id": booking_id,
        "arrvied_city": "HONG KONG",
        "arrived_city_title": "Hong Kong",
        "origin_city": "Ha Noi",
        "origin_iata_code": arrival["route"][0] or "HAN",
        "arrive_day": arrival["date"].day,
        "arrive_month_MMM": arrival["date"].strftime("%b").upper(),
        "arrive_year_yyyy": arrival["date"].year,
        "arrive_day_name": arrival["date"].strftime("%A").upper(),
        "arrive_day_name_title": arrival["date"].strftime("%A"),
        "arrive_date_text": arrival["date"].strftime("%d/%m/%Y"),
        "arrive_flight_number": arrival["number"],
        "arrived_iata_code": arrival["route"][1] or "HKG",
        "arrive_depart_time": arrival["departure_time"],
        "arrive_arrival_time": arrival["arrival_time"],
        "arrive_depart_terminal": "2",
        "arrive_arrival_terminal": "1",
        "arrive_airline": carrier_names.get(arrival["carrier_code"], arrival["carrier_code"]),
        "arrive_aircraft": "",
        "departure_day": departure["date"].day,
        "departure_month_MMM": departure["date"].strftime("%b").upper(),
        "departure_year_yyyy": departure["date"].year,
        "departure_day_name": departure["date"].strftime("%A").upper(),
        "departure_day_name_title": departure["date"].strftime("%A"),
        "departure_date_text": departure["date"].strftime("%d/%m/%Y"),
        "departure_flight_number": departure["number"],
        "departure_iata_code": departure["route"][0] or "HKG",
        "departure_depart_time": departure["departure_time"],
        "departure_arrival_time": departure["arrival_time"],
        "departure_depart_terminal": "1",
        "departure_arrival_terminal": "2",
        "departure_airline": carrier_names.get(departure["carrier_code"], departure["carrier_code"]),
        "departure_aircraft": "",
        "bags_ticket_number": "",
        "reservation_url": "",
    }
    template_name = choice(("fl_hk.docx", "hk_fl_2.docx"))
    return str(render_pdf(TEMPLATES / template_name, context, Path(output_dir), "fl_hk"))
