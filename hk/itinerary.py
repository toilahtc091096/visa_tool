"""Hong Kong itinerary (docs/hk_spec.md HK-B2): a day-by-day plan from the trip (days, flights, hotel).

- plan(case)      -> the plan (title, dates, flights, days with Morning / Noon / Afternoon / Evening lines)
- summary(case)   -> the same plan in <= 300 characters for the form (leisureItineraryInfo)
- render_pdf(case)-> PDF bytes from hk/templates/itinerary.docx (made from init_5N4D.docx by
                     scripts/hk_make_itinerary_template.py), uploaded to ImmD as OTHER "lich_trinh.pdf"

Day 1 = arrival + hotel, last day = check-out + flight back. Each activity day groups nearby areas,
and Day 1's evening is chosen for the selected hotel neighborhood.
"""
from __future__ import annotations

import re
import tempfile
from datetime import timedelta
from pathlib import Path

from hk.models import HkCase, parse_date

TEMPLATE = Path(__file__).resolve().parent / "templates" / "itinerary.docx"
SUMMARY_MAX = 300
FILE_NAME = "lich_trinh.pdf"

HOME_BY_AIRPORT = {"HAN": "HANOI", "SGN": "HO CHI MINH CITY", "DAD": "DA NANG", "CXR": "NHA TRANG",
                   "HPH": "HAI PHONG", "PQC": "PHU QUOC", "VCA": "CAN THO", "VII": "VINH", "HUI": "HUE"}

# (heading, short name for the summary, lines)
ACTIVITY_DAYS = [
    ("KOWLOON", "Wong Tai Sin, Chi Lin, Mong Kok, Temple Street", [
        ("Morning", "Visit Wong Tai Sin Temple and Chi Lin Nunnery."),
        ("Noon", "Have lunch and visit Nan Lian Garden."),
        ("Afternoon", "Continue south to Mong Kok for shopping."),
        ("Evening", "Have dinner at Temple Street Night Market."),
    ]),
    ("LANTAU ISLAND", "Ngong Ping 360, Big Buddha", [
        ("Morning", "Ride the Ngong Ping 360 cable car to Lantau Island and visit the Tian Tan Buddha."),
        ("Noon", "Vegetarian lunch at Po Lin Monastery."),
        ("Afternoon", "Visit Tai O fishing village if time permits, then return to Tung Chung."),
        ("Evening", "Have dinner near Tung Chung or return to the hotel and rest."),
    ]),
    ("DISNEYLAND", "Disneyland", [
        ("08:30", "Breakfast at the hotel, then take the MTR to Hong Kong Disneyland."),
        ("Daytime", "Enjoy the rides, parades and shows of the theme park."),
        ("Evening", "Watch the night show at the castle, return to the hotel and rest."),
    ]),
    ("CENTRAL - THE PEAK", "Central, The Peak", [
        ("Morning", "Take the Peak Tram to Victoria Peak and the Sky Terrace."),
        ("Noon", "Lunch in Central."),
        ("Afternoon", "Visit Man Mo Temple and walk along Hollywood Road and the Central - Mid-Levels Escalator."),
        ("Evening", "Return to Kowloon for dinner, or watch the Symphony of Lights from the Tsim Sha Tsui waterfront."),
    ]),
    ("SOUTHERN HONG KONG", "Ocean Park, Repulse Bay", [
        ("Morning", "Visit Ocean Park on Hong Kong Island's south side."),
        ("Noon", "Have lunch inside the park."),
        ("Afternoon", "Continue the park visit; if time permits, take a bus or taxi to Repulse Bay."),
        ("Evening", "Have dinner in the south side or return to the hotel and rest."),
    ]),
    ("STANLEY - ABERDEEN", "Stanley, Aberdeen", [
        ("Morning", "Visit Stanley Market and Stanley waterfront."),
        ("Noon", "Lunch at Stanley Plaza."),
        ("Afternoon", "Sampan ride in Aberdeen Harbour."),
        ("Evening", "Dinner in Causeway Bay and shopping."),
    ]),
    ("SAI KUNG", "Sai Kung", [
        ("Morning", "Visit Sai Kung town and the waterfront."),
        ("Noon", "Seafood lunch in Sai Kung."),
        ("Afternoon", "Boat trip around the islands of Sai Kung."),
        ("Evening", "Return to the hotel and rest."),
    ]),
]


def _arrival_evening(hotel: str, address: str) -> str:
    """Suggest dinner and a short walk close to the selected Kowloon hotel."""
    location = f"{hotel} {address}".upper()
    if "THE KOWLOON HOTEL" in location or "NATHAN ROAD" in location:
        return "Have dinner in Tsim Sha Tsui and take a short walk along the Victoria Harbour waterfront."
    if "HARBOUR PLAZA 8 DEGREES" in location or "KOWLOON CITY ROAD" in location:
        return "Have dinner around Kowloon City and explore the nearby local food streets."
    if "HARBOUR PLAZA METROPOLIS" in location or "METROPOLIS DRIVE" in location:
        return "Have dinner near Hung Hom Station and take a short walk along the waterfront."
    if "KERRY HOTEL" in location or "HUNG LUEN ROAD" in location:
        return "Have dinner around Hung Hom Bay and rest after checking in."
    if "HARBOUR GRAND KOWLOON" in location or "TAK FUNG STREET" in location:
        return "Have dinner in Whampoa Garden and take a short walk along the Hung Hom waterfront."
    return "Have dinner near the hotel and rest after checking in."


def _flight(text: str) -> dict:
    """'VN592 01/03/2027 10:25 HAN-HKG 13:30' -> {no, date, times, airports}. Any part may be missing."""
    text = (text or "").upper()
    tokens = text.split()
    no = tokens[0] if tokens and not re.match(r"^\d{2}/\d{2}/\d{4}$", tokens[0]) else ""
    date = (re.search(r"\b\d{2}/\d{2}/\d{4}\b", text) or [""])[0]
    times = re.findall(r"\b\d{1,2}:\d{2}\b", text)
    airports = [a for a in re.findall(r"\b[A-Z]{3}\b", text) if a in HOME_BY_AIRPORT or a == "HKG"]
    return {"no": no, "date": date, "times": times, "airports": airports}


def _flight_line(f: dict, home: str, outbound: bool, fallback_date: str) -> str:
    if not f["no"]:
        return f"Flight on {fallback_date}." if outbound else f"Flight back on {fallback_date}."
    times = f["times"]
    a, b = ("HOME", "HKG") if outbound else ("HKG", "HOME")
    code = next((x for x in f["airports"] if x != "HKG"), "")
    here = code or home.title()
    a, b = (here if x == "HOME" else x for x in (a, b))
    line = f"{f['no']}, {f['date'] or fallback_date}"
    if len(times) >= 2:
        line += f", {times[0]} ({a}) to {times[1]} ({b})"
    elif times:
        line += f", {times[0]} ({a})"
    return line


def _home(case: HkCase) -> str:
    for text in (case.trip.flight_arr, case.trip.flight_dep):
        for code in _flight(text)["airports"]:
            if code in HOME_BY_AIRPORT:
                return HOME_BY_AIRPORT[code]
    return "VIETNAM"


def plan(case: HkCase) -> dict:
    t = case.trip
    start = parse_date(t.entry_date)
    end = start + timedelta(days=t.days - 1)
    home = _home(case)
    arr, dep = _flight(t.flight_arr), _flight(t.flight_dep)
    hotel = t.accommodation.title()
    hotel_addr = t.accommodation_address.title()
    arr_no = f" on {arr['no']}" if arr["no"] else ""
    dep_no = f" on {dep['no']}" if dep["no"] else ""
    arr_time = f", arriving at {arr['times'][1]}" if len(arr["times"]) >= 2 else ""
    dep_time = dep["times"][0] if dep["times"] else ""

    days: list[dict] = []
    shorts: list[str] = []
    if t.days == 1:
        days.append({"title": f"DAY 1: {home} - HONG KONG - {home}", "items": [
            ("Morning", f"Fly to Hong Kong{arr_no}{arr_time}."),
            ("Daytime", "Visit Victoria Harbour, Tsim Sha Tsui and the Avenue of Stars."),
            (dep_time or "Evening", f"Fly back to {home.title()}{dep_no}."),
        ]})
    else:
        days.append({"title": f"DAY 1: {home} - HONG KONG", "items": [
            ("Morning", f"Fly to Hong Kong{arr_no}{arr_time}."),
            ("Afternoon", f"Check in at {hotel}, {hotel_addr}, and rest."),
            ("Evening", _arrival_evening(t.accommodation, t.accommodation_address)),
        ]})
        for i in range(t.days - 2):
            head, short, items = ACTIVITY_DAYS[i % len(ACTIVITY_DAYS)]
            days.append({"title": f"DAY {i + 2}: HONG KONG - {head}", "items": items})
            if i < len(ACTIVITY_DAYS):
                shorts.append(short)
        days.append({"title": f"DAY {t.days}: HONG KONG - {home}", "items": [
            ("Morning", f"Breakfast, check out of {hotel} and last shopping."),
            (dep_time or "Afternoon", f"Fly back to {home.title()}{dep_no}."),
        ]})
    for d in days:
        d["lines"] = [{"label": label, "text": text} for label, text in d.pop("items")]

    nights = t.days - 1
    return {
        "title": f"{t.days} DAY{'S' if t.days > 1 else ''} {nights} NIGHT{'S' if nights != 1 else ''}",
        "date_range": f"{start:%d/%m/%Y} to {end:%d/%m/%Y}",
        "outbound": _flight_line(arr, home, True, f"{start:%d/%m/%Y}"),
        "return_flight": _flight_line(dep, home, False, f"{end:%d/%m/%Y}"),
        "days": days,
        "start": f"{start:%d/%m/%Y}", "end": f"{end:%d/%m/%Y}",
        "arr_no": arr["no"], "dep_no": dep["no"], "hotel": hotel, "hotel_address": hotel_addr, "shorts": shorts,
    }


def summary(case: HkCase, p: dict | None = None) -> str:
    """The plan in <= 300 characters (trip.itinerary typed by staff wins)."""
    if case.trip.itinerary.strip():
        return case.trip.itinerary.strip()[:SUMMARY_MAX]
    p = p or plan(case)
    arr = f" by {p['arr_no']}" if p["arr_no"] else ""
    dep = f" by {p['dep_no']}" if p["dep_no"] else ""
    head = f"Leisure trip {p['title'].lower()}. Arrive {p['start']}{arr}, stay at {p['hotel']}."
    tail = f" Leave {p['end']}{dep}. Details in {FILE_NAME}."
    if len(head + tail) > SUMMARY_MAX:
        tail = f" Leave {p['end']}{dep}."
    middle = ""
    for i, short in enumerate(p["shorts"]):
        part = f" Day {i + 2}: {short}."
        if len(head + middle + part + tail) > SUMMARY_MAX:
            break
        middle += part
    return (head + middle + tail)[:SUMMARY_MAX]


def render_docx(case: HkCase, out: Path, p: dict | None = None) -> Path:
    from docxtpl import DocxTemplate
    tpl = DocxTemplate(str(TEMPLATE))
    tpl.render(p or plan(case))
    tpl.save(str(out))
    return out


def render_pdf(case: HkCase, p: dict | None = None) -> bytes:
    from generate_file.docx_to_pdf import convert_docx_to_pdf
    with tempfile.TemporaryDirectory(prefix="hk_itin_") as tmp:
        docx = render_docx(case, Path(tmp) / "lich_trinh.docx", p)
        pdf = Path(tmp) / FILE_NAME
        convert_docx_to_pdf(str(docx), str(pdf))
        return pdf.read_bytes()
