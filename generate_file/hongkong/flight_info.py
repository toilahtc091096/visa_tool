from __future__ import annotations

from datetime import datetime
from random import choice
from pathlib import Path
from typing import Any

import fitz

from generate_file.hongkong._common import TEMPLATES, parse_flight


def _render_pdf_reference(context: dict[str, Any], output_dir: Path) -> str:
    """Fill the original Hong Kong ticket PDF without Word reflowing its fixed layout."""
    source = TEMPLATES / "hk_fl_2.pdf"
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "fl_hk.pdf"
    pdf = fitz.open(source)
    page = pdf[0]
    spans = [
        span
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        for span in line.get("spans", [])
        if span.get("text", "").strip()
    ]

    def span_for(text: str, occurrence: int = 0) -> dict:
        matches = [span for span in spans if span["text"].strip() == text]
        if len(matches) <= occurrence:
            raise ValueError(f"Missing ticket source text: {text!r} #{occurrence + 1}")
        return matches[occurrence]

    fields: list[tuple[dict, str, fitz.Rect | None, float | None, int]] = []

    def add(source_text: str, value: str, occurrence: int = 0, *, rect=None, size=None, align=fitz.TEXT_ALIGN_LEFT):
        fields.append((span_for(source_text, occurrence), str(value), rect, size, align))

    add("22:26 3/12/26", context["issued_at"], rect=fitz.Rect(22, 12, 120, 27), size=8)
    add("DOU6B7_NGO-QUANG-TUNG_Reservation_Details", context["file_label"],
        rect=fitz.Rect(365, 12, 650, 27), size=8)
    add("DOU6B7", context["booking_id"], rect=fitz.Rect(125, 110, 295, 148), size=28,
        align=fitz.TEXT_ALIGN_CENTER)
    add("(MR)  NGO QUANG TUNG", context["passenger"], rect=fitz.Rect(80, 258, 510, 280), size=14)

    add("(Friday) 01/01/2027 Ha Noi - Hong Kong", context["outbound_heading"],
        rect=fitz.Rect(245, 331, 630, 355), size=16, align=fitz.TEXT_ALIGN_CENTER)
    add("Ha Noi (HAN)", context["outbound_origin"], rect=fitz.Rect(70, 368, 290, 392), size=16)
    add("Depart Time: 08:55", context["outbound_departure"], rect=fitz.Rect(70, 395, 290, 419), size=16)
    add("01/01/2027 (Friday)", context["outbound_departure_date"], rect=fitz.Rect(70, 419, 290, 443), size=16)
    add("Terminal: 2", f"Terminal: {context['outbound_departure_terminal']}",
        rect=fitz.Rect(70, 443, 290, 467), size=16)
    add("Hong Kong (HKG)", context["outbound_destination"], rect=fitz.Rect(311, 368, 530, 392), size=16)
    add("Arrival Time: 11:55", context["outbound_arrival"], rect=fitz.Rect(311, 395, 530, 419), size=16)
    add("01/01/2027", context["outbound_arrival_date"], rect=fitz.Rect(311, 419, 530, 443), size=16)
    add("Terminal: 1", f"Terminal: {context['outbound_arrival_terminal']}",
        rect=fitz.Rect(311, 443, 530, 467), size=16)
    add("Airline:", "Airline:", rect=fitz.Rect(545, 358, 604, 382), size=16)
    add("Airline:", context["outbound_airline"], rect=fitz.Rect(628, 358, 775, 382), size=16)
    add("Flight: 9G530", context["outbound_flight"], rect=fitz.Rect(545, 382, 775, 406), size=16)
    add("Aircraft: 32Q", context["outbound_aircraft"], rect=fitz.Rect(545, 406, 775, 430), size=16)

    add("(Monday) 04/01/2027 Hong Kong - Ha Noi", context["return_heading"],
        rect=fitz.Rect(245, 480, 630, 504), size=16, align=fitz.TEXT_ALIGN_CENTER)
    add("Hong Kong (HKG)", context["return_origin"], occurrence=1,
        rect=fitz.Rect(70, 516, 290, 540), size=16)
    add("Depart Time: 12:55", context["return_departure"], rect=fitz.Rect(70, 543, 290, 567), size=16)
    add("04/01/2027 (Monday)", context["return_departure_date"], rect=fitz.Rect(70, 567, 290, 591), size=16)
    add("Terminal: 1", f"Terminal: {context['return_departure_terminal']}", occurrence=1,
        rect=fitz.Rect(70, 591, 290, 615), size=16)
    add("Ha Noi (HAN)", context["return_destination"], occurrence=1, rect=fitz.Rect(311, 516, 530, 540), size=16)
    add("Arrival Time: 14:00", context["return_arrival"], rect=fitz.Rect(311, 543, 530, 567), size=16)
    add("04/01/2027", context["return_arrival_date"], rect=fitz.Rect(311, 567, 530, 591), size=16)
    add("Terminal: 2", f"Terminal: {context['return_arrival_terminal']}", occurrence=1,
        rect=fitz.Rect(311, 591, 530, 615), size=16)
    add("Airline:", "Airline:", occurrence=1, rect=fitz.Rect(545, 506, 604, 530), size=16)
    add("Airline:", context["return_airline"], occurrence=1,
        rect=fitz.Rect(628, 506, 775, 530), size=16)
    add("Flight: 9G531", context["return_flight"], rect=fitz.Rect(545, 530, 775, 554), size=16)
    add("Aircraft: 32Q", context["return_aircraft"], occurrence=1,
        rect=fitz.Rect(545, 554, 775, 578), size=16)
    add("https://onlineticket.com.vn/MatVe/PRO/261203BKCD2226SH11923/EN",
        "https://onlineticket.com.vn", rect=fitz.Rect(22, 1163, 310, 1178), size=8)

    for span, _, _, _, _ in fields:
        source_rect = fitz.Rect(span["bbox"])
        page.add_redact_annot(
            fitz.Rect(source_rect.x0 - 0.35, source_rect.y0 - 0.35,
                      source_rect.x1 + 0.35, source_rect.y1 + 0.35),
            fill=False,
        )
    page.apply_redactions(images=0, graphics=0)

    regular = Path("C:/Windows/Fonts/arial.ttf")
    bold = Path("C:/Windows/Fonts/arialbd.ttf")
    for span, value, box, fontsize, align in fields:
        source_rect = box or fitz.Rect(span["bbox"])
        rect = fitz.Rect(source_rect.x0 - 0.5, source_rect.y0 - 1.5,
                         source_rect.x1 + 0.5, source_rect.y1 + 1.5)
        font_path = bold if span.get("flags", 0) & 16 else regular
        color_int = span.get("color", 0)
        color = ((color_int >> 16 & 255) / 255, (color_int >> 8 & 255) / 255, (color_int & 255) / 255)
        start_size = fontsize or span.get("size", 12)
        fontname = "ArialBold" if font_path == bold else "Arial"
        current_size = start_size
        while current_size >= start_size * 0.72:
            spare = page.insert_textbox(
                rect, value, fontname=fontname, fontfile=str(font_path), fontsize=current_size,
                color=color, align=align, lineheight=1.0,
            )
            if spare >= 0:
                break
            current_size -= 0.5
        else:
            page.insert_textbox(rect, value, fontname="helv", fontsize=start_size * 0.72,
                                color=color, align=align, lineheight=1.0)
    pdf.save(target, garbage=4, deflate=True)
    pdf.close()
    return str(target)


def render_flight_ticket_output_pdf(payload: dict[str, Any], output_dir: str | Path) -> str:
    """Render the new HK ticket layout directly from its source PDF."""
    arrival = parse_flight(payload.get("flight_arr", ""))
    departure = parse_flight(payload.get("flight_dep", ""))
    names = [str(name).strip().upper() for name in payload.get("names", []) if str(name).strip()]
    if not names:
        raise ValueError("Thiếu tên hành khách cho vé Hồng Kông")
    booking_id = "".join(choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") for _ in range(6))
    carrier_names = {"VN": "Vietnam Airlines", "9G": "Sun PhuQuoc Airways"}
    cities = {"HAN": "Ha Noi", "HKG": "Hong Kong"}
    arrive_from, arrive_to = arrival["route"]
    depart_from, depart_to = departure["route"]
    arrive_airline = carrier_names.get(arrival["carrier_code"], arrival["carrier_code"])
    departure_airline = carrier_names.get(departure["carrier_code"], departure["carrier_code"])
    arrive_city = cities.get(arrive_from, arrive_from or "Ha Noi")
    arrive_destination = cities.get(arrive_to, arrive_to or "Hong Kong")
    departure_city = cities.get(depart_from, depart_from or "Hong Kong")
    departure_destination = cities.get(depart_to, depart_to or "Ha Noi")
    now = datetime.now()
    issued_at = f"{now:%H:%M} {now.day}/{now:%m/%y}"
    passenger = "  (MR) " + " / ".join(names)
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
        "outbound_heading": f"({arrival['date']:%A}) {arrival['date']:%d/%m/%Y} {arrive_city} - {arrive_destination}",
        "outbound_origin": f"{arrive_city} ({arrive_from or 'HAN'})",
        "outbound_departure": f"Depart Time: {arrival['departure_time']}",
        "outbound_departure_date": f"{arrival['date']:%d/%m/%Y} ({arrival['date']:%A})",
        "outbound_departure_terminal": "2",
        "outbound_destination": f"{arrive_destination} ({arrive_to or 'HKG'})",
        "outbound_arrival": f"Arrival Time: {arrival['arrival_time']}",
        "outbound_arrival_date": arrival["date"].strftime("%d/%m/%Y"),
        "outbound_arrival_terminal": "1",
        "outbound_airline": arrive_airline,
        "outbound_flight": f"Flight: {arrival['code']}",
        "outbound_aircraft": f"Aircraft: {'32Q' if arrival['carrier_code'] == '9G' else '321'}",
        "return_heading": f"({departure['date']:%A}) {departure['date']:%d/%m/%Y} {departure_city} - {departure_destination}",
        "return_origin": f"{departure_city} ({depart_from or 'HKG'})",
        "return_departure": f"Depart Time: {departure['departure_time']}",
        "return_departure_date": f"{departure['date']:%d/%m/%Y} ({departure['date']:%A})",
        "return_departure_terminal": "1",
        "return_destination": f"{departure_destination} ({depart_to or 'HAN'})",
        "return_arrival": f"Arrival Time: {departure['arrival_time']}",
        "return_arrival_date": departure["date"].strftime("%d/%m/%Y"),
        "return_arrival_terminal": "2",
        "return_airline": departure_airline,
        "return_flight": f"Flight: {departure['code']}",
        "return_aircraft": f"Aircraft: {'32Q' if departure['carrier_code'] == '9G' else '321'}",
    }
    return _render_pdf_reference(context, Path(output_dir))
