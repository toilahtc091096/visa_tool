from __future__ import annotations

import random
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from jinja2 import Environment

from generate_file.hongkong._common_bk import TEMPLATES, render_pdf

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


def _single_line(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _clip(text: str, limit: int) -> str:
    value = _single_line(text)
    if len(value) <= limit:
        return value
    return value[: max(0, limit - 3)].rstrip(" ,") + "..."


def _is_default_hotel(name: str, address: str) -> bool:
    normalized_name = re.sub(r"[^A-Z0-9]", "", name.upper())
    normalized_address = re.sub(r"[^A-Z0-9]", "", address.upper())
    return (
        (not normalized_name and not normalized_address)
        or normalized_name == "HARBOURGRANDKOWLOON"
        or normalized_address
        in {"20TAKFUNGSTHUNGHOMKOWLOON", "20TAKFUNGSTREETWHAMPOAGARDENHUNGHOMKOWLOON"}
    )


def render_hotel_output_pdf(payload: dict[str, Any], output_dir: str | Path) -> str:
    """Render an HK hotel confirmation with the case stay and one of two hotel profiles."""
    first = payload["first"]
    end = payload["end"]
    names = [
        str(name).strip().upper()
        for name in payload.get("names", [])
        if str(name).strip()
    ]
    if not isinstance(first, date) or not isinstance(end, date) or end <= first:
        raise ValueError("Ngày nhận/trả phòng không hợp lệ")
    if not names:
        raise ValueError("Thiếu tên khách trong xác nhận khách sạn")

    supplied_hotel = payload.get("hotel") or {}
    supplied_name = str(
        supplied_hotel.get("name") or payload.get("hotel_name") or ""
    ).strip()
    supplied_address = str(
        supplied_hotel.get("address") or payload.get("hotel_address") or ""
    ).strip()
    known_hotel = next(
        (
            profile
            for profile in HOTELS
            if supplied_name.casefold() == profile["name"].casefold()
            or re.sub(r"[^A-Z0-9]", "", supplied_address.upper())
            == re.sub(r"[^A-Z0-9]", "", profile["address"].upper())
        ),
        None,
    )
    if _is_default_hotel(supplied_name, supplied_address):
        hotel = random.choice(HOTELS).copy()
    elif known_hotel:
        hotel = known_hotel.copy()
    else:
        hotel = HOTELS[0].copy()
        hotel.update(supplied_hotel)
        hotel["name"] = (
            supplied_hotel.get("name") or payload.get("hotel_name") or hotel["name"]
        )
        hotel["address"] = (
            supplied_hotel.get("address")
            or payload.get("hotel_address")
            or hotel["address"]
        )
        for key in ("phone", "name_cn", "address_cn", "room_type", "promotion"):
            if payload.get(f"hotel_{key}"):
                hotel[key] = payload[f"hotel_{key}"]

    cancel_day = first - timedelta(days=2)
    hotel_address = re.sub(
        r"\bWHAMPOA GARDEN,?\s*", "", str(hotel["address"]), flags=re.IGNORECASE
    )
    hotel_address = re.sub(r"\s+STREET\b", " St", hotel_address, flags=re.IGNORECASE)
    hotel_name = str(hotel["name"]).title()
    hotel_name_cn = hotel.get("name_cn", HOTELS[0]["name_cn"])
    hotel_address_cn = hotel.get("address_cn", HOTELS[0]["address_cn"])
    hotel_phone = hotel.get("phone") or payload.get("hotel_phone") or HOTELS[0]["phone"]
    cancel_fee = 25
    rooms = (len(names) + 1) // 2
    total = f"{hotel.get('total_price_hkd', payload.get('total_price_hkd', 1380 * (end - first).days * rooms)):,.2f}"
    book_ref = f"{random.randint(1000, 9999)}.{random.randint(100000, 999999)}"
    client = ", ".join(names)
    client_single_line = client.replace(" ", "\u00a0")
    hotel_address_line = _clip(hotel_address, 42)
    hotel_address_cn_line = _clip(hotel_address_cn, 34)
    promotion_line = _clip(hotel.get("promotion", "Standard Rate"), 34)
    context = {
        "names": names,
        "client": client_single_line,
        "guest_phone": hotel_phone,
        "book_id": str(random.randint(100000000, 999999999)),
        "book_ref": book_ref,
        "member_id": str(random.randint(100000000, 999999999)),
        "country": "Vietnam / Việt Nam",
        "hotel_name": hotel_name,
        "hotel_name_cn": hotel_name_cn,
        "hotel_address": hotel_address_line,
        "hotel_address_cn": hotel_address_cn_line,
        "hotel_phone": hotel_phone,
        "address_contact": f"{hotel_address_cn}  |  Tel: {hotel_phone}",
        "extra_beds": 0,
        "number_of_children": 0,
        "rooms": rooms,
        "adults": len(names),
        "children": 0,
        "room_type": hotel.get("room_type", "Superior"),
        "promotion": promotion_line,
        "cancel_day": cancel_day.day,
        "cancel_month": cancel_day.strftime("%B").upper(),
        "cancel_year": cancel_day.year,
        "cancel_days": 2,
        "cancel_fee": cancel_fee,
        "cancel_date": cancel_day.strftime("%B %d, %Y"),
        "benefits": hotel.get("included_benefits", "WiFi miễn phí"),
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
        "payment_statement_vi": (
            "Quý khách đã chọn thanh toán sau. Vào ngày thanh toán, quý khách sẽ bị tính phí bằng loại "
            f"tiền tệ quý khách đã chọn, tương đương với HKD {total} dựa trên tỷ giá Bloomberg vào ngày đó. "
            "Khoản ước tính trên dựa trên tỷ giá ngày hôm nay của Bloomberg. Nhà phát hành thẻ của quý khách "
            "có thể thu phí đối với các giao dịch bằng loại tiền tệ này."
        ),
        "special": hotel.get("special_requests_notice", ""),
        "promo": hotel.get("promotion", "Standard Rate"),
        "property_text": f"{hotel_name_cn}\n({hotel_name})\n{hotel_name_cn}",
        "address_text": f"{hotel_address}\n{hotel_address_cn}",
    }

    cancellation_vi = (
        f"Chính sách hủy phòng: Đơn đặt phòng không có rủi ro! Hủy trước {cancel_day.day} tháng "
        f"{cancel_day.month}, {cancel_day.year} và quý khách sẽ không phải thanh toán bất cứ khoản nào! "
        f"Bất kỳ việc hủy phòng nào nhận được trong vòng 2 ngày trước ngày đến sẽ phải trả một khoản tiền là "
        f"{context['cancel_fee']}% giá trị đặt phòng. Không đến khách sạn hoặc chỗ nghỉ sẽ được giải quyết "
        f"như là Vắng Mặt và sẽ phải trả một khoản tiền là {context['cancel_fee']}% giá trị đặt phòng "
        f"(Quy định của khách sạn)."
    )
    context["cancellation_vi"] = cancellation_vi
    context["benefits"] = context["benefits"]
    context["number_of_children"] = context["children"]
    context["special_requests_vi"] = (
        "Tất cả Yêu Cầu Đặc Biệt được đáp ứng tùy theo khả năng của khách sạn khi khách hàng nhận phòng."
    )
    env = Environment(autoescape=True)
    return str(
        render_pdf(
            TEMPLATES / "hk_hotel_template.docx",
            context,
            Path(output_dir),
            "ht_hk",
            env,
        )
    )
