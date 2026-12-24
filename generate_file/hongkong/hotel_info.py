from __future__ import annotations

import random
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from jinja2 import Environment

from generate_file.hongkong._common import TEMPLATES, render_pdf


def render_hotel_output_pdf(payload: dict[str, Any], output_dir: str | Path) -> str:
    """Render the legacy Hong Kong hotel confirmation form with case data."""
    first = payload["first"]
    end = payload["end"]
    names = [str(name).strip().upper() for name in payload.get("names", []) if str(name).strip()]
    if not isinstance(first, date) or not isinstance(end, date) or end <= first:
        raise ValueError("Ngày nhận/trả phòng không hợp lệ")
    if not names:
        raise ValueError("Thiếu tên khách trong xác nhận khách sạn")

    hotel = payload.get("hotel") or {}
    cancel_day = first - timedelta(days=2)
    hotel_address = hotel.get("address") or payload.get("hotel_address") or "20 Tak Fung St, Hung Hom, Kowloon"
    hotel_address = re.sub(r"\bWHAMPOA GARDEN,?\s*", "", str(hotel_address), flags=re.IGNORECASE)
    hotel_address = re.sub(r"\s+STREET\b", " St", hotel_address, flags=re.IGNORECASE)
    hotel_name = hotel.get("name") or payload.get("hotel_name") or "Harbour Grand Kowloon"
    hotel_name = str(hotel_name).title()
    hotel_name_cn = hotel.get("name_cn", "香港九龍海逸君綽酒店")
    hotel_address_cn = hotel.get("address_cn", "香港紅磡德豐街20號")
    hotel_phone = hotel.get("phone") or payload.get("hotel_phone") or "+852 2996 8020"
    template_name = random.choice(("ht_hk.docx", "hk_ht_2.docx"))

    context = {
        "names": names,
        "client": ", ".join(names),
        "guest_phone": hotel_phone,
        "book_id": f"{random.randint(100000000, 999999999)}",
        "book_ref": f"{random.randint(1000, 9999)}.{random.randint(100000, 999999)}",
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
        "room_type": hotel.get("room_type", "Superior"),
        "promotion": hotel.get("promotion", "Standard Rate"),
        "cancel_day": cancel_day.day,
        "cancel_month": cancel_day.strftime("%B").upper(),
        "cancel_year": cancel_day.year,
        "cancel_days": 2,
        "cancel_fee": 33 if template_name == "hk_ht_2.docx" else 100,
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
        "total": f"{hotel.get('total_price_hkd', 1380 * (end - first).days * ((len(names) + 1) // 2)):,.2f}",
        "special": hotel.get("special_requests_notice", ""),
        "promo": hotel.get("promotion", "Standard Rate"),
    }
    env = Environment(autoescape=True)
    return str(render_pdf(TEMPLATES / template_name, context, Path(output_dir), "ht_hk", env))
