"""Body of POST /run-hk from a classified job (docs/hk_spec.md HK-F4).

Sources, in this order of trust:
  - the leave request (don_nghi, read by n8n WF-HK-18): trip dates = leave dates (HK-F6), over the form's
  - the customer form typed on /web/hk (job.draft_json.form): phone, email, marital, group, trip dates…
  - what n8n read from the files (job.result_json.files[].data): passport, CCCD address, job, deposit, visas
  - the system's ticket + hotel (hk/travel.py): flights, hotel, and the 2 PDFs copied into the job folder
The itinerary is made later by /run-hk itself (hk/itinerary.py) from the trip, unless the folder has lich_trinh.
"""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from hk import immd_codes, jobs, travel
from hk.models import DEPOSIT_KINDS, INCOME_KINDS, LEAVE_KINDS, VISIT_KINDS, RunHkRequest, parse_date

ROOT = Path(__file__).resolve().parent.parent

# field -> label shown in the "missing" list
LABELS = {
    "applicant.surname": "Họ (hộ chiếu)", "applicant.given_names": "Tên (hộ chiếu)", "applicant.sex": "Giới tính (hộ chiếu)",
    "applicant.dob": "Ngày sinh (hộ chiếu)", "applicant.place_of_birth": "Nơi sinh (hộ chiếu)",
    "applicant.passport_no": "Số hộ chiếu", "applicant.passport_issue": "Ngày cấp hộ chiếu",
    "applicant.passport_expiry": "Ngày hết hạn hộ chiếu", "applicant.passport_place": "Nơi cấp hộ chiếu",
    "applicant.address_lines": "Địa chỉ thường trú (CCCD mặt sau)", "applicant.email": "Email khách",
    "applicant.phone": "Số điện thoại khách", "applicant.marital": "Tình trạng hôn nhân",
    "job.occupation": "Nghề nghiệp (CMCV)", "trip.entry_date": "Ngày đến HK",
}


def _ok(f: dict) -> bool:
    return not f.get("error")


def _first(files: list[dict], kinds: set[str] | tuple[str, ...], key: str):
    """First non-empty data[key] of the files of these kinds, in the order of kinds."""
    for k in kinds:
        for f in files:
            if f["kind"] == k and _ok(f):
                v = (f.get("data") or {}).get(key)
                if v not in (None, "", [], 0):
                    return v
    return None


def _applicant(files: list[dict], form: dict) -> dict:
    main = next((f for f in files if f["kind"] == "passport" and _ok(f)), None)
    p = (main or {}).get("data") or {}
    a = {k: p.get(k) or "" for k in ("surname", "given_names", "sex", "dob", "place_of_birth", "passport_no",
                                      "passport_issue", "passport_expiry", "passport_place")}
    a["nationality"] = p.get("nationality") or "VNM"
    a["address_lines"] = _first(files, ("cccd_sau", "cccd", "cccd_truoc"), "address_lines") or []
    for k in ("email", "phone", "marital"):
        a[k] = (form.get("applicant") or {}).get(k) or ""
    return a


def _job(files: list[dict], form: dict) -> dict:
    income = [f for f in files if f["kind"] in INCOME_KINDS and _ok(f)]
    first = next((f["data"] for f in income if (f.get("data") or {}).get("occupation")), {})
    salaries = [int((f.get("data") or {}).get("salary_vnd_avg") or 0) for f in income]
    deposit = sum(int((f.get("data") or {}).get("balance_vnd") or 0) for f in files if f["kind"] in DEPOSIT_KINDS and _ok(f))
    return {
        "customer_group": (form.get("job") or {}).get("customer_group") or "employee",
        "occupation": first.get("occupation", ""),
        "employer_name": first.get("employer_name", ""),
        "employer_address_lines": first.get("employer_address_lines") or [],
        "salary_vnd_avg": max(salaries) if any(salaries) else None,
        "deposit_vnd": deposit or None,
    }


HISTORY_MONTHS = 36         # ImmD asks for the trips of the last 36 months
HISTORY_MAX = 3             # 3 rows in each section of the form
_HK_NAMES = {"HONG KONG", "HONGKONG", "HKG", "HKSAR", "DHK", "HONG KONG SAR"}


def _dmy_key(d: str) -> str:
    return d[6:] + d[3:5] + d[:2]


def _months_ago(today: date, months: int) -> date:
    y, m = divmod(today.year * 12 + today.month - 1 - months, 12)
    return date(y, m + 1, min(today.day, 28))


def _history(files: list[dict], ftrip: dict, today: date, notes: list[str]) -> tuple[list[dict], list[dict]]:
    """(previous_hk, previous_visits) from the trips n8n read off old visas / stamps (WF-HK-16).
    Hong Kong -> previous_hk (purpose VISIT), other countries -> previous_visits; last 36 months, newest first,
    at most 3 each. A list typed on the form wins over what was read."""
    since = _months_ago(today, HISTORY_MONTHS)
    seen, hk, other = set(), [], []
    for f in files:
        if f["kind"] not in VISIT_KINDS or not _ok(f):
            continue
        for t in (f.get("data") or {}).get("trips") or []:
            country, day = str(t.get("country") or "").strip().upper(), str(t.get("entry_date") or "")
            if not country or not day or (country, day) in seen:
                continue
            seen.add((country, day))
            try:
                d = parse_date(day)
            except ValueError:
                continue
            if d > today:
                notes.append(f"{f['name']}: ngày nhập cảnh {country} {day} sau hôm nay, bỏ qua")
            elif d < since:
                notes.append(f"{f['name']}: {country} {day} quá {HISTORY_MONTHS} tháng, không khai")
            elif country in _HK_NAMES:
                hk.append({"date": day, "purpose": "VISIT", "file": f["name"]})
            elif not immd_codes.visit_country_code(country):
                notes.append(f"{f['name']}: nước {country} không có trong danh sách ImmD, nhập tay ở form nếu cần")
            else:
                other.append({"date": day, "country": country, "file": f["name"]})
    out = []
    for typed, read, label in ((ftrip.get("previous_hk") or [], hk, "lần vào Hồng Kông"),
                               (ftrip.get("previous_visits") or [], other, "chuyến nước khác")):
        read.sort(key=lambda v: _dmy_key(v["date"]), reverse=True)
        if typed:
            if read:
                notes.append(f"Form đã khai {label}: không dùng {len(read)} chuyến đọc từ visa / dấu")
            out.append(typed)
            continue
        if len(read) > HISTORY_MAX:
            notes.append(f"Đọc được {len(read)} {label} trong {HISTORY_MONTHS} tháng, khai {HISTORY_MAX} chuyến gần nhất")
        out.append(read[:HISTORY_MAX])
    return out[0], out[1]


def _visit_index(f: dict, visits: list[dict]) -> int:
    """Row (1..3) of previous_visits this visa / stamp file proves, 0 if none."""
    for i, v in enumerate(visits):
        if v.get("file") == f["name"]:
            return i + 1
    for t in (f.get("data") or {}).get("trips") or []:          # visits typed on the form: match by country
        for i, v in enumerate(visits):
            if str(t.get("country") or "").upper() == str(v.get("country") or "").upper():
                return i + 1
    return 0


def _leave(files: list[dict]) -> dict:
    """Data of the first leave request with both dates read (days > 0), else {}."""
    for f in files:
        d = f.get("data") or {}
        if f["kind"] in LEAVE_KINDS and _ok(f) and d.get("leave_from") and int(d.get("days") or 0) > 0:
            return d
    return {}


def curl(job_id: str) -> str:
    """Dry-run curl of the body saved as run_hk_<job>.json (same body: preview, itinerary, form)."""
    port = os.getenv("PORT", "10000")
    return (f'curl -sS -X POST "http://127.0.0.1:{port}/run-hk" -H "X-Api-Key: $VISA_API_KEY" \\\n'
            f'     -H "Content-Type: application/json" --data @run_hk_{job_id}.json -o ket_qua_{job_id}.json')


def build(job: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    """{body, missing, notes, system_files, curl}. body is a dry-run /run-hk body on the job's R2 folder."""
    result = job.get("result_json") or {}
    files = [f for f in result.get("files") or [] if isinstance(f, dict)]
    if job.get("status") != "done" or not files:
        raise jobs.HkJobError("Job chưa đọc xong (chờ n8n)", 409)
    form = (job.get("draft_json") or {}).get("form") or {}
    ftrip = form.get("trip") or {}
    missing: list[str] = []
    notes: list[str] = []

    applicant = _applicant(files, form)
    if sum(1 for f in files if f["kind"] == "passport") != 1:
        missing.append("Hộ chiếu khách chính: cần đúng 1 file (hộ chiếu người đi cùng đặt tên cv_<tên>)")

    entry, days = ftrip.get("entry_date") or "", int(ftrip.get("days") or travel.DEFAULT_DAYS)
    leave = _leave(files)
    if leave:
        if (leave["leave_from"], int(leave["days"])) != (entry, days):
            notes.append(f"Ngày đi / về lấy theo đơn xin nghỉ: {leave['leave_from']} → {leave['leave_to']} ({leave['days']} ngày)"
                         + (f", form ghi {entry} ({days} ngày)" if entry else ""))
        entry, days = leave["leave_from"], int(leave["days"])
        if parse_date(entry) <= (today or date.today()):
            missing.append(f"Đơn xin nghỉ: ngày đi {entry} đã qua")
    elif any(f["kind"] in LEAVE_KINDS for f in files):
        notes.append("Có đơn xin nghỉ nhưng không đọc được ngày: dùng ngày của form")
    trip = {
        "entry_date": entry, "days": days, "journeys": ftrip.get("journeys") or "S", "tour": bool(ftrip.get("tour")),
        "itinerary": ftrip.get("itinerary") or "", "previous_hk": [], "previous_visits": [], "companions": [],
        **(travel.trip_fields(entry, days) if entry else {}),
    }
    hk_rows, visit_rows = _history(files, ftrip, today or date.today(), notes)
    by_name = {f["name"]: f for f in files}
    for i, c in enumerate(ftrip.get("companions") or []):
        d = (by_name.get(c.get("file")) or {}).get("data") or {}
        comp = {k: d.get(k) or "" for k in ("surname", "given_names", "sex", "dob")}
        comp.update(nationality=d.get("nationality") or "VNM", relation=c.get("relation") or "")
        for k in ("surname", "given_names", "sex", "dob"):
            if not comp[k]:
                missing.append(f"Người đi cùng {i + 1} ({c.get('file')}): không đọc được {k}")
        trip["companions"].append(comp)

    case_files, signature = [], ""
    for f in files:
        if f["kind"] == "signature":
            signature = f["name"]
            continue
        cf = {"name": f["name"], "kind": f["kind"]}
        if f["kind"] in VISIT_KINDS:
            n = _visit_index(f, visit_rows)
            if n:
                cf["visit_index"] = n
            else:                                    # proves no declared trip: ImmD slot "Other"
                cf["kind"] = "khac"
                notes.append(f"{f['name']}: không khớp chuyến nước ngoài nào được khai, tải lên mục Other")
        case_files.append(cf)
        if f.get("error"):
            notes.append(f"{f['name']}: {f['error']}")

    trip["previous_hk"] = [{k: v for k, v in r.items() if k != "file"} for r in hk_rows]
    trip["previous_visits"] = [{k: v for k, v in r.items() if k != "file"} for r in visit_rows]

    system_files = []
    for kind in ("ve", "dat_phong"):
        if not any(f["kind"] == kind for f in case_files):
            case_files.append({"name": travel.CASE_FILE[kind], "kind": kind})
            system_files.append(kind)
    if system_files:
        notes.append(f"Vé + phòng lấy từ hệ thống ({travel.SOURCE['label']}): chỉ để thử, KHÔNG Submit đơn này")

    job_part = _job(files, form)
    if leave and not job_part["occupation"]:          # no CMCV read: position / employer of the leave request
        job_part.update(occupation=leave.get("position", ""), employer_name=job_part["employer_name"] or leave.get("employer_name", ""))
    case = {"job_id": job["job_id"], "house": job.get("house") or "", "applicant": applicant, "job": job_part,
            "trip": trip, "files": case_files, "signature": {"name": signature}}
    body = {"dry_run": True, "r2_folder": job["prefix"].strip("/"), "case": case}

    for key, label in LABELS.items():
        part, field = key.split(".")
        if not ((trip if part == "trip" else case[part]).get(field)):
            missing.append(label)
    if not signature:
        missing.append("Chữ ký khách (chu_ky)")
    try:
        RunHkRequest.model_validate(body)
    except ValidationError as exc:
        for e in exc.errors():
            loc = ".".join(str(p) for p in e["loc"])
            short = ".".join(str(p) for p in e["loc"][1:3])
            if short not in LABELS:                              # already listed by label above
                missing.append(f"{loc}: {e['msg']}")
    return {"body": body, "missing": list(dict.fromkeys(missing)), "notes": notes, "system_files": system_files,
            "curl": curl(job["job_id"])}


def put_system_files(job: dict[str, Any], kinds: list[str], case: dict[str, Any] | None = None) -> None:
    """Generate the system ticket / hotel PDFs for this case and copy them to its R2 folder."""
    generated: dict[str, bytes] = {}
    if case:
        from datetime import timedelta

        from generate_file.hongkong.flight_info import render_flight_ticket_output_pdf
        from generate_file.hongkong.hotel_info import render_hotel_output_pdf

        applicant = case.get("applicant") or {}
        trip = case.get("trip") or {}
        names = [" ".join(x for x in (applicant.get("surname"), applicant.get("given_names")) if x)]
        names.extend(" ".join(x for x in (c.get("surname"), c.get("given_names")) if x)
                     for c in trip.get("companions", []))
        output_dir = ROOT / "resources" / "hongkong" / "output" / (applicant.get("passport_no") or "unknown")
        # trip not filled in yet (no flights / entry date): keep the fixed system files, as before
        if "ve" in kinds and trip.get("flight_arr") and trip.get("flight_dep"):
            path = render_flight_ticket_output_pdf({
                "names": names, "flight_arr": trip.get("flight_arr", ""), "flight_dep": trip.get("flight_dep", ""),
            }, output_dir)
            generated["ve"] = Path(path).read_bytes()
        if "dat_phong" in kinds and trip.get("entry_date"):
            first = parse_date(trip["entry_date"])
            end = first + timedelta(days=int(trip.get("days", travel.DEFAULT_DAYS)) - 1)
            path = render_hotel_output_pdf({
                "names": names, "first": first, "end": end,
                "hotel_name": trip.get("accommodation"), "hotel_address": trip.get("accommodation_address"),
                "guest_phone": applicant.get("phone", ""),
                "output_dir": output_dir,
            }, output_dir)
            generated["dat_phong"] = Path(path).read_bytes()
    for kind in kinds:
        data = generated.get(kind) or travel.file_bytes(kind)
        jobs.r2_put(job["prefix"] + travel.CASE_FILE[kind], data, "application/pdf")
