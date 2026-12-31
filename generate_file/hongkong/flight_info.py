from __future__ import annotations

from datetime import datetime
from random import choice
from pathlib import Path
from typing import Any

from jinja2 import Environment

from generate_file.hongkong._common_bk import TEMPLATES, parse_flight, render_pdf


def render_flight_ticket_output_pdf(
    payload: dict[str, Any], output_dir: str | Path
) -> str:
    """Render the new HK ticket layout directly from its source PDF."""
    arrival = parse_flight(payload.get("flight_arr", ""))
    departure = parse_flight(payload.get("flight_dep", ""))
    # Top block is the outbound leg, bottom the return: the earlier date always goes on top.
    if arrival["date"] > departure["date"]:
        arrival["date"], departure["date"] = departure["date"], arrival["date"]
    passenger_data = payload.get("passengers") or []
    if passenger_data:
        passengers = [
            {
                "name": str(person.get("name", "")).strip().upper(),
                "sex": str(person.get("sex", "")).strip().upper(),
            }
            for person in passenger_data
            if str(person.get("name", "")).strip()
        ]
    else:
        raw_names = [
            str(name).strip().upper()
            for name in payload.get("names", [])
            if str(name).strip()
        ]
        sexes = payload.get("sexes", [])
        passengers = [
            {
                "name": name,
                "sex": str(sexes[i] if i < len(sexes) else "").strip().upper(),
            }
            for i, name in enumerate(raw_names)
        ]
    names = [person["name"] for person in passengers]
    if not names:
        raise ValueError("Thiếu tên hành khách cho vé Hồng Kông")
    booking_id = "".join(
        choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") for _ in range(6)
    )
    cities = {"HAN": "Ha Noi", "HKG": "Hong Kong"}
    arrive_from, arrive_to = arrival["route"]
    depart_from, depart_to = departure["route"]
    arrive_city = cities.get(arrive_from, arrive_from or "Ha Noi")
    arrive_destination = cities.get(arrive_to, arrive_to or "Hong Kong")
    departure_city = cities.get(depart_from, depart_from or "Hong Kong")
    departure_destination = cities.get(depart_to, depart_to or "Ha Noi")
    now = datetime.now()
    issued_at = f"{now:%H:%M} {now.day}/{now:%m/%y}"
    titles = {"M": "MR", "F": "MRS"}
    passenger = " / ".join(
        (
            (f"({titles[person['sex']]}) " if person["sex"] in titles else "")
            + person["name"]
            if index == 0
            else f"{index + 1}."
            + (f"({titles[person['sex']]}) " if person["sex"] in titles else "")
            + person["name"]
        )
        for index, person in enumerate(passengers)
    )
    context = {
        "names": names,
        "booking_id": booking_id,
        "file_label": f"{booking_id}_{'-'.join(names[0].split())}_Reservation_Details",
        "issued_at": issued_at,
        "passenger": passenger,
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
        "departure_aircraft": "",
        "bags_ticket_number": "",
        "reservation_url": "",
        "outbound_heading": f"({arrival['date']:%A}) {arrival['date']:%d/%m/%Y} {arrive_city} - {arrive_destination}",
        "outbound_origin": f"{arrive_city} ({arrive_from or 'HAN'})",
        "outbound_departure": f"Depart Time: {arrival['departure_time']}",
        "outbound_departure_date": f"{arrival['date']:%d/%m/%Y} ({arrival['date']:%A})",
        "outbound_departure_terminal": "2",
        "outbound_destination": f"{arrive_destination} ({arrive_to or 'HKG'})",
        "outbound_arrival": f"Arrival Time: {arrival['arrival_time']}",
        "outbound_arrival_date": arrival["date"].strftime("%d/%m/%Y"),
        "outbound_arrival_terminal": "1",
        "outbound_flight": f"Flight: {arrival['code']}",
        "return_heading": f"({departure['date']:%A}) {departure['date']:%d/%m/%Y} {departure_city} - {departure_destination}",
        "return_origin": f"{departure_city} ({depart_from or 'HKG'})",
        "return_departure": f"Depart Time: {departure['departure_time']}",
        "return_departure_date": f"{departure['date']:%d/%m/%Y} ({departure['date']:%A})",
        "return_departure_terminal": "1",
        "return_destination": f"{departure_destination} ({depart_to or 'HAN'})",
        "return_arrival": f"Arrival Time: {departure['arrival_time']}",
        "return_arrival_date": departure["date"].strftime("%d/%m/%Y"),
        "return_arrival_terminal": "2",
        "return_flight": f"Flight: {departure['code']}",
    }
    context.update(
        {
            "issued_time": now.strftime("%H:%M"),
            "issued_date": f"{now.day}/{now:%m/%y}",
            "outbound_flight": f"Flight: {arrival['code']}",
            "outbound_departure": f"Depart Time: {arrival['departure_time']}",
            "outbound_arrival": f"Arrival Time: {arrival['arrival_time']}",
            "return_flight": f"Flight: {departure['code']}",
            "return_departure": f"Depart Time: {departure['departure_time']}",
            "return_arrival": f"Arrival Time: {departure['arrival_time']}",
        }
    )
    return str(
        render_pdf(
            TEMPLATES / "hk_flight_template.docx",
            context,
            Path(output_dir),
            "fl_hk",
            Environment(autoescape=True),
        )
    )
