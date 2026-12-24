"""Ticket + hotel of a Hong Kong case (docs/hk_spec.md 3.1 A, HK-F4).

The ticket and the hotel booking come from the system that makes them, not from the customer's folder,
and n8n does not read them. Until that system is wired in, SOURCE is the original files the user gave
(resources/hongkong/he_thong/, PDF of Ve_VNA_*.docx and ve_bandau_*.docx): fixed flights + hotel, the
dates follow the trip. Test only: those files carry another name and other dates, never Submit a case
made with them.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from secrets import choice, randbelow

from hk.models import parse_date

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "resources" / "hongkong" / "he_thong"

# What the system gives for one trip. Hotel names/addresses are resolved through ImmD addresslookup.
_FILES = {"ve": "ve.pdf", "dat_phong": "dat_phong.pdf"}  # in FILES_DIR
# Flights of the sample ticket resources/hongkong/hk_fl_2.pdf (the layout the ticket is rendered on):
# carrier and times as there, the 3-digit number is drawn on every trip_fields call (see random_flight).
CARRIER = "9G"
FLIGHT = {
    "arr": {"from": "HAN", "dep_time": "08:55", "arr_time": "11:55"},
    "dep": {"to": "HAN", "dep_time": "12:55", "arr_time": "14:00"},
}
SOURCES = [
    {"label": "file goc tam (resources/hongkong/he_thong)", "files": _FILES,
     "hotel": "HARBOUR GRAND KOWLOON", "hotel_address": "20 TAK FUNG STREET, WHAMPOA GARDEN, HUNG HOM, KOWLOON"},
    {"label": "khach san tra cuu Hong Kong", "files": _FILES,
     "hotel": "HARBOUR PLAZA METROPOLIS", "hotel_address": "7 METROPOLIS DRIVE, HUNG HOM, KOWLOON"},
    {"label": "khach san tra cuu Hong Kong", "files": _FILES,
     "hotel": "HARBOUR PLAZA 8 DEGREES", "hotel_address": "199 KOWLOON CITY ROAD, TOKWAWAN, KOWLOON"},
    {"label": "khach san tra cuu Hong Kong", "files": _FILES,
     "hotel": "KERRY HOTEL HONG KONG", "hotel_address": "38 HUNG LUEN ROAD, HUNG HOM BAY, KOWLOON"},
    {"label": "khach san tra cuu Hong Kong", "files": _FILES,
     "hotel": "THE KOWLOON HOTEL", "hotel_address": "19-21 NATHAN ROAD, TSIM SHA TSUI, KOWLOON"},
]
SOURCE = choice(SOURCES)

# Name of the system's files inside the case folder (r2 prefix of the job): never clashes with a customer file.
CASE_FILE = {"ve": "ve_he_thong.pdf", "dat_phong": "dat_phong_he_thong.pdf"}

SUGGEST_DAYS = 75       # entry date the page proposes: today + 75 days (2-3 months ahead)
DEFAULT_DAYS = 5        # 5N4D, like resources/hongkong/init_5N4D.docx


def suggest_entry(today: date | None = None) -> date:
    return (today or date.today()) + timedelta(days=SUGGEST_DAYS)


def random_flight() -> tuple[str, str]:
    """('9G530', '9G531'): random even 3-digit outbound number, the return flight is the next one."""
    n = 100 + 2 * randbelow(450)  # 100, 102, ... 998
    return f"{CARRIER}{n:03d}", f"{CARRIER}{n + 1:03d}"


def trip_fields(entry_date: str, days: int) -> dict[str, str]:
    """accommodation, accommodation_address, flight_arr, flight_dep of models.Trip for these dates.

    Flights use the format hk/itinerary.py reads: '9G530 01/03/2027 08:55 HAN-HKG 11:55'.
    """
    start = parse_date(entry_date)
    end = start + timedelta(days=max(int(days), 1) - 1)
    a, d = FLIGHT["arr"], FLIGHT["dep"]
    no_arr, no_dep = random_flight()
    return {
        "accommodation": SOURCE["hotel"],
        "accommodation_address": SOURCE["hotel_address"],
        "flight_arr": f"{no_arr} {start:%d/%m/%Y} {a['dep_time']} {a['from']}-HKG {a['arr_time']}",
        "flight_dep": f"{no_dep} {end:%d/%m/%Y} {d['dep_time']} HKG-{d['to']} {d['arr_time']}",
    }


def file_bytes(kind: str) -> bytes:
    """PDF of the system's ticket ("ve") or hotel booking ("dat_phong")."""
    path = FILES_DIR / SOURCE["files"][kind]
    return path.read_bytes()


def is_system_file(name: str, kind: str) -> bool:
    """The case lists the system's ticket / hotel under CASE_FILE's name: made from the case, never fetched."""
    return CASE_FILE.get(kind) == name


def render(kind: str, case: dict, output_dir: Path | None = None) -> bytes | None:
    """PDF of the ticket ("ve") or hotel booking ("dat_phong") made from the case (/run-hk body "case"),
    with generate_file/hongkong, using the new flight template and choosing one of two
    hotel profiles and layouts; hk_ht_2 is filled directly on its source PDF.

    None while the trip lacks what it needs (flights for the ticket, entry date for the hotel).
    A copy stays in output_dir (default resources/hongkong/output/<passport>/) for staff to check.
    """
    applicant = case.get("applicant") or {}
    trip = case.get("trip") or {}
    passengers = [{
        "name": " ".join(x for x in (applicant.get("surname"), applicant.get("given_names")) if x),
        "sex": applicant.get("sex"),
    }]
    passengers.extend({
        "name": " ".join(x for x in (c.get("surname"), c.get("given_names")) if x),
        "sex": c.get("sex"),
    } for c in trip.get("companions", []))
    passengers = [p for p in passengers if p["name"].strip()]
    names = [p["name"] for p in passengers]
    out = output_dir or ROOT / "resources" / "hongkong" / "output" / (applicant.get("passport_no") or "unknown")
    if kind == "ve":
        if not (trip.get("flight_arr") and trip.get("flight_dep")):
            return None
        from generate_file.hongkong.flight_info import render_flight_ticket_output_pdf
        path = render_flight_ticket_output_pdf(
            {"passengers": passengers, "flight_arr": trip["flight_arr"], "flight_dep": trip["flight_dep"]}, out)
    elif kind == "dat_phong":
        if not trip.get("entry_date"):
            return None
        from generate_file.hongkong.hotel_info import render_hotel_output_pdf
        first = parse_date(trip["entry_date"])
        end = first + timedelta(days=max(int(trip.get("days") or DEFAULT_DAYS), 2) - 1)
        path = render_hotel_output_pdf({
            "names": names, "first": first, "end": end,
            "hotel_name": trip.get("accommodation"), "hotel_address": trip.get("accommodation_address"),
            "guest_phone": applicant.get("phone", ""),
        }, out)
    else:
        raise ValueError(f"kind không phải vé / phòng: {kind}")
    return Path(path).read_bytes()
