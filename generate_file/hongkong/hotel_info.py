from __future__ import annotations

import random
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import fitz
from jinja2 import Environment

from generate_file.hongkong._common import TEMPLATES, render_pdf


HOTELS = (
    {
        "name": "Harbour Grand Kowloon",
        "name_cn": "香港九龍海逸君綽酒店",
        "address": "20 Tak Fung St, Hung Hom, Kowloon",
        "address_cn": "香港紅磡德豐街20號",
        "phone": "+852 2996 8020",
        "room_type": "Superior",
        "promotion": "Standard Rate",
    },
    {
        "name": "Ramada Hong Kong Harbour View",
        "name_cn": "華美達海景酒店",
        "address": "239 Queen's Road West, Hong Kong Island West, Hong Kong, Hong Kong SAR, China, 852",
        "address_cn": "皇后大道西239號（港鐵西營盤站出口A1）, 港島西區, 香港, 中國香港, 852",
        "phone": "+852 2599 9888",
        "room_type": "Standard City View Room",
        "promotion": "For Full Promotion details and conditions see confirmation email",
    },
)


def _is_default_hotel(name: str, address: str) -> bool:
    normalized_name = re.sub(r"[^A-Z0-9]", "", name.upper())
    normalized_address = re.sub(r"[^A-Z0-9]", "", address.upper())
    return (not normalized_name and not normalized_address) or normalized_name == "HARBOURGRANDKOWLOON" \
        or normalized_address in {"20TAKFUNGSTHUNGHOMKOWLOON", "20TAKFUNGSTREETWHAMPOAGARDENHUNGHOMKOWLOON"}


def _render_pdf_reference(context: dict[str, Any], output_dir: Path) -> str:
    """Fill the original hotel confirmation PDF while preserving its exact layout."""
    source = TEMPLATES / "hk_ht_2.pdf"
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "ht_hk.pdf"
    pdf = fitz.open(source)
    page = pdf[0]
    spans = [
        span
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        for span in line.get("spans", [])
        if span.get("text", "").strip()
    ]
    fields: list[tuple[list[dict], str, fitz.Rect, float, str, int]] = []

    def find(text: str, occurrence: int = 0) -> dict:
        matches = [span for span in spans if span["text"].strip() == text]
        if len(matches) <= occurrence:
            raise ValueError(f"Missing hotel source text: {text!r} #{occurrence + 1}")
        return matches[occurrence]

    def add(text: str, value: str, rect: tuple[float, float, float, float], *, size=7.3,
            font="Tahoma", occurrence=0):
        fields.append(([find(text, occurrence)], str(value), fitz.Rect(rect), size, font, fitz.TEXT_ALIGN_LEFT))

    def add_group(source_spans: list[dict], value: str, rect: tuple[float, float, float, float], *, size=7.3,
                  font="Tahoma", align=fitz.TEXT_ALIGN_LEFT):
        fields.append((source_spans, str(value), fitz.Rect(rect), size, font, align))

    def y_between(y0: float, y1: float, x0: float = 140) -> list[dict]:
        return [span for span in spans if x0 <= span["bbox"][0] < 300 and y0 <= span["bbox"][1] < y1]

    # IDs and guest data.
    add("1805852691", context["book_id"], (143, 98, 290, 111), font="Tahoma-Bold")
    add("6479426982", context["book_ref"], (143, 114, 290, 127), font="Tahoma-Bold")
    add("6479426982", context["book_ref"], (220, 414, 315, 431), size=6.8,
        font="Tahoma-Bold", occurrence=1)
    add("QUANG TUNG NGO", context["client"], (143, 130, 290, 143), font="Tahoma-Bold")
    add("300500206", context["member_id"], (143, 146, 290, 159), font="Tahoma-Bold")
    add("Vietnam / Vietnam", context["country"], (143, 162, 290, 175), font="Tahoma-Bold")

    # Property name and address occupy fixed cells in the source PDF.
    add_group(y_between(176, 207), context["property_text"], (143, 176, 286, 208), size=7.1,
              font="DroidSansFallback")
    add_group(y_between(211, 260), context["address_text"], (143, 211, 286, 260), size=6.5,
              font="DroidSansFallback")
    add("+85225999888", context["hotel_phone"], (143, 264, 286, 278), font="Tahoma-Bold")

    # Room and rate details.
    for source_value, key, box in (
        ("1", "rooms", (458, 99, 550, 113)),
        ("0", "extra_beds", (458, 117, 550, 131)),
        ("1", "adults", (458, 134, 550, 148)),
        ("0", "children", (458, 151, 550, 165)),
    ):
        occurrence = 1 if key in {"adults", "children"} else 0
        add(source_value, str(context[key]), box, font="Tahoma-Bold", occurrence=occurrence)
    add("Standard City View Room", context["room_type"], (416, 169, 550, 184), font="Tahoma-Bold")
    add("For Full Promotion details and conditions see confirmation email", context["promotion"],
        (303, 200, 552, 216), size=6.8)

    cancellation = (
        f"Cancellation Policy: Stay flexible! Cancel for free before {context['cancel_date']}. "
        f"Any cancellation received within 2 days prior to the arrival date will incur a charge of "
        f"{context['cancel_fee']}% of the booking value. Failure to arrive at your hotel or property will be treated as a No-Show "
        f"and will incur a charge of {context['cancel_fee']}% of the booking value (Hotel policy)."
    )
    cancel_spans = [span for span in spans if span["text"].strip().startswith(("Cancellation Policy:", "of 33%", "policy"))]
    add_group(cancel_spans, cancellation, (44, 285, 555, 318), size=7.0)
    add_group([find("Benefits Included -")], f"Benefits Included - {context['benefits']}",
              (44, 324, 555, 339), size=7.3)

    # Stay dates, payment reference, and guest list.
    add("January 1, 2027", context["arrival_text"], (126, 346, 225, 361), font="Tahoma-Bold")
    add("January 4, 2027", context["departure_text"], (331, 346, 430, 361), font="Tahoma-Bold")
    add("You will pay HKD 3,622.90 to the property on your check-in date of Friday, January 1, 2027.",
        context["payment_text"], (41, 449, 553, 462), size=7.1)
    add("Guest List: QUANG TUNG NGO", f"Guest List: {context['client']}", (41, 459, 553, 472), size=7.1)

    for source_spans, _, _, _, _, _ in fields:
        for span in source_spans:
            rect = fitz.Rect(span["bbox"])
            page.add_redact_annot(fitz.Rect(rect.x0 - .3, rect.y0 - .3, rect.x1 + .3, rect.y1 + .3), fill=False)
    page.apply_redactions(images=0, graphics=0)

    font_names = {"Tahoma": "Tahoma", "Tahoma-Bold": "TahomaBold", "DroidSansFallback": "Droid"}
    system_fonts = {
        "Tahoma": "C:/Windows/Fonts/tahoma.ttf",
        "Tahoma-Bold": "C:/Windows/Fonts/tahomabd.ttf",
        "DroidSansFallback": "C:/Windows/Fonts/msjh.ttc",
    }
    for name, fontname in font_names.items():
        page.insert_font(fontname=fontname, fontfile=system_fonts[name])

    for _, value, rect, size, font, align in fields:
        fontname = font_names[font]
        current_size = size
        while current_size >= size * .72:
            spare = page.insert_textbox(rect, value, fontname=fontname, fontsize=current_size,
                                        color=(0, 0, 0), align=align, lineheight=1.0)
            if spare >= 0:
                break
            current_size -= .25
        else:
            page.insert_textbox(rect, value, fontname=fontname, fontsize=size * .72,
                                color=(0, 0, 0), align=align, lineheight=1.0)
    pdf.subset_fonts()
    pdf.save(target, garbage=4, deflate=True)
    pdf.close()
    return str(target)


def render_hotel_output_pdf(payload: dict[str, Any], output_dir: str | Path) -> str:
    """Render an HK hotel confirmation with the case stay and one of two hotel profiles."""
    first = payload["first"]
    end = payload["end"]
    names = [str(name).strip().upper() for name in payload.get("names", []) if str(name).strip()]
    if not isinstance(first, date) or not isinstance(end, date) or end <= first:
        raise ValueError("Ngày nhận/trả phòng không hợp lệ")
    if not names:
        raise ValueError("Thiếu tên khách trong xác nhận khách sạn")

    supplied_hotel = payload.get("hotel") or {}
    supplied_name = str(supplied_hotel.get("name") or payload.get("hotel_name") or "").strip()
    supplied_address = str(supplied_hotel.get("address") or payload.get("hotel_address") or "").strip()
    known_hotel = next((profile for profile in HOTELS if supplied_name.casefold() == profile["name"].casefold()
                        or re.sub(r"[^A-Z0-9]", "", supplied_address.upper()) ==
                        re.sub(r"[^A-Z0-9]", "", profile["address"].upper())), None)
    if _is_default_hotel(supplied_name, supplied_address):
        hotel = random.choice(HOTELS).copy()
    elif known_hotel:
        hotel = known_hotel.copy()
    else:
        hotel = HOTELS[0].copy()
        hotel.update(supplied_hotel)
        hotel["name"] = supplied_hotel.get("name") or payload.get("hotel_name") or hotel["name"]
        hotel["address"] = supplied_hotel.get("address") or payload.get("hotel_address") or hotel["address"]
        for key in ("phone", "name_cn", "address_cn", "room_type", "promotion"):
            if payload.get(f"hotel_{key}"):
                hotel[key] = payload[f"hotel_{key}"]

    cancel_day = first - timedelta(days=2)
    hotel_address = re.sub(r"\bWHAMPOA GARDEN,?\s*", "", str(hotel["address"]), flags=re.IGNORECASE)
    hotel_address = re.sub(r"\s+STREET\b", " St", hotel_address, flags=re.IGNORECASE)
    hotel_name = str(hotel["name"]).title()
    hotel_name_cn = hotel.get("name_cn", HOTELS[0]["name_cn"])
    hotel_address_cn = hotel.get("address_cn", HOTELS[0]["address_cn"])
    hotel_phone = hotel.get("phone") or payload.get("hotel_phone") or HOTELS[0]["phone"]
    template_name = random.choice(("ht_hk.docx", "hk_ht_2.docx"))
    cancel_fee = 33 if template_name == "hk_ht_2.docx" else 100
    rooms = (len(names) + 1) // 2
    total = f"{hotel.get('total_price_hkd', payload.get('total_price_hkd', 1380 * (end - first).days * rooms)):,.2f}"
    book_ref = f"{random.randint(1000, 9999)}.{random.randint(100000, 999999)}"
    context = {
        "names": names,
        "client": ", ".join(names),
        "guest_phone": hotel_phone,
        "book_id": str(random.randint(100000000, 999999999)),
        "book_ref": book_ref,
        "member_id": str(random.randint(100000000, 999999999)),
        "country": "Vietnam / Việt Nam",
        "hotel_name": hotel_name,
        "hotel_name_cn": hotel_name_cn,
        "hotel_address": hotel_address,
        "hotel_address_cn": hotel_address_cn,
        "hotel_phone": hotel_phone,
        "address_contact": f"{hotel_address_cn}  |  Tel: {hotel_phone}",
        "extra_beds": 0,
        "number_of_children": 0,
        "rooms": rooms,
        "adults": len(names),
        "children": 0,
        "room_type": hotel.get("room_type", "Superior"),
        "promotion": hotel.get("promotion", "Standard Rate"),
        "cancel_day": cancel_day.day,
        "cancel_month": cancel_day.strftime("%B").upper(),
        "cancel_year": cancel_day.year,
        "cancel_days": 2,
        "cancel_fee": cancel_fee,
        "cancel_date": cancel_day.strftime("%B %d, %Y"),
        "benefits": hotel.get("included_benefits", "Free Wi-Fi"),
        "first": first.day,
        "f_month_num": first.month,
        "f_month_text": first.strftime("%B").upper(),
        "weekday": first.strftime("%A").upper(),
        "f_year": first.year,
        "end": end.day,
        "e_month_num": end.month,
        "e_month_text": end.strftime("%B").upper(),
        "e_day_name": end.strftime("%A").upper(),
        "arrival_text": f"{first.strftime('%B')} {first.day}, {first.year}",
        "departure_text": f"{end.strftime('%B')} {end.day}, {end.year}",
        "card_type": hotel.get("card_type", "MasterCard"),
        "card_last4": str(hotel.get("card_last4") or random.randint(1000, 9999)),
        "total": total,
        "payment_text": f"You will pay HKD {total} to the property on your check-in date of {first.strftime('%A, %B')} {first.day}, {first.year}.",
        "special": hotel.get("special_requests_notice", ""),
        "promo": hotel.get("promotion", "Standard Rate"),
        "property_text": f"{hotel_name_cn}\n({hotel_name})\n{hotel_name_cn}",
        "address_text": f"{hotel_address}\n{hotel_address_cn}",
    }

    if template_name == "hk_ht_2.docx":
        return _render_pdf_reference(context, Path(output_dir))

    env = Environment(autoescape=True)
    return str(render_pdf(TEMPLATES / template_name, context, Path(output_dir), "ht_hk", env))
