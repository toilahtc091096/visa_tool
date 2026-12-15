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

from hk.models import parse_date

ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = ROOT / "resources" / "hongkong" / "he_thong"

# What the system gives for one trip. Flights are the same every day; the dates are the trip's.
SOURCE = {
    "label": "file gốc tạm (resources/hongkong/he_thong)",
    "files": {"ve": "ve.pdf", "dat_phong": "dat_phong.pdf"},          # in FILES_DIR
    "arr": {"no": "VN592", "from": "HAN", "dep_time": "10:25", "arr_time": "13:30"},
    "dep": {"no": "VN593", "to": "HAN", "dep_time": "14:30", "arr_time": "15:35"},
    "hotel": "HARBOUR GRAND KOWLOON",
    "hotel_address": "20 TAK FUNG STREET, WHAMPOA GARDEN, HUNG HOM, KOWLOON",
}
# Name of the system's files inside the case folder (r2 prefix of the job): never clashes with a customer file.
CASE_FILE = {"ve": "ve_he_thong.pdf", "dat_phong": "dat_phong_he_thong.pdf"}

SUGGEST_DAYS = 75       # entry date the page proposes: today + 75 days (2-3 months ahead)
DEFAULT_DAYS = 5        # 5N4D, like resources/hongkong/init_5N4D.docx


def suggest_entry(today: date | None = None) -> date:
    return (today or date.today()) + timedelta(days=SUGGEST_DAYS)


def trip_fields(entry_date: str, days: int) -> dict[str, str]:
    """accommodation, accommodation_address, flight_arr, flight_dep of models.Trip for these dates.

    Flights use the format hk/itinerary.py reads: 'VN592 01/03/2027 10:25 HAN-HKG 13:30'.
    """
    start = parse_date(entry_date)
    end = start + timedelta(days=max(int(days), 1) - 1)
    a, d = SOURCE["arr"], SOURCE["dep"]
    return {
        "accommodation": SOURCE["hotel"],
        "accommodation_address": SOURCE["hotel_address"],
        "flight_arr": f"{a['no']} {start:%d/%m/%Y} {a['dep_time']} {a['from']}-HKG {a['arr_time']}",
        "flight_dep": f"{d['no']} {end:%d/%m/%Y} {d['dep_time']} HKG-{d['to']} {d['arr_time']}",
    }


def file_bytes(kind: str) -> bytes:
    """PDF of the system's ticket ("ve") or hotel booking ("dat_phong")."""
    path = FILES_DIR / SOURCE["files"][kind]
    return path.read_bytes()
