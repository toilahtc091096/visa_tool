"""Body of POST /run-hk from a classified job (docs/hk_spec.md HK-F4).

Sources, in this order of trust:
  - the customer form typed on /web/hk (job.draft_json.form): phone, email, marital, group, trip dates…
  - what n8n read from the files (job.result_json.files[].data): passport, CCCD address, job, deposit, visas
  - the system's ticket + hotel (hk/travel.py): flights, hotel, and the 2 PDFs copied into the job folder
The itinerary is made later by /run-hk itself (hk/itinerary.py) from the trip, unless the folder has lich_trinh.
"""
from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from hk import jobs, travel
from hk.models import DEPOSIT_KINDS, INCOME_KINDS, VISIT_KINDS, RunHkRequest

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


def _visits(files: list[dict], typed: list[dict]) -> list[dict]:
    """Previous visits: typed on the form, else the visas n8n read (newest first, at most 3)."""
    if typed:
        return typed
    seen, out = set(), []
    for f in files:
        if f["kind"] in VISIT_KINDS and _ok(f):
            for t in (f.get("data") or {}).get("trips") or []:
                if t.get("country") and t.get("entry_date") and (t["country"], t["entry_date"]) not in seen:
                    seen.add((t["country"], t["entry_date"]))
                    out.append({"date": t["entry_date"], "country": t["country"]})
    out.sort(key=lambda v: v["date"][6:] + v["date"][3:5] + v["date"][:2], reverse=True)
    return out[:3]


def _visit_index(f: dict, visits: list[dict]) -> int:
    for t in (f.get("data") or {}).get("trips") or []:
        for i, v in enumerate(visits):
            if t.get("country") and t["country"] == v["country"].upper():
                return i + 1
    return 1


def build(job: dict[str, Any]) -> dict[str, Any]:
    """{body, missing, notes, system_files}. body is a dry-run /run-hk body on the job's R2 folder."""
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
    trip = {
        "entry_date": entry, "days": days, "journeys": ftrip.get("journeys") or "S", "tour": bool(ftrip.get("tour")),
        "itinerary": ftrip.get("itinerary") or "", "previous_hk": ftrip.get("previous_hk") or [],
        "previous_visits": _visits(files, ftrip.get("previous_visits") or []), "companions": [],
        **(travel.trip_fields(entry, days) if entry else {}),
    }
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
            cf["visit_index"] = _visit_index(f, trip["previous_visits"])
        case_files.append(cf)
        if f.get("error"):
            notes.append(f"{f['name']}: {f['error']}")

    system_files = []
    for kind in ("ve", "dat_phong"):
        if not any(f["kind"] == kind for f in case_files):
            case_files.append({"name": travel.CASE_FILE[kind], "kind": kind})
            system_files.append(kind)
    if system_files:
        notes.append(f"Vé + phòng lấy từ hệ thống ({travel.SOURCE['label']}): chỉ để thử, KHÔNG Submit đơn này")

    case = {"job_id": job["job_id"], "house": job.get("house") or "", "applicant": applicant, "job": _job(files, form),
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
    return {"body": body, "missing": list(dict.fromkeys(missing)), "notes": notes, "system_files": system_files}


def put_system_files(job: dict[str, Any], kinds: list[str]) -> None:
    """Copy the system's ticket / hotel PDF into the job's R2 folder, where /run-hk fetches the files."""
    for kind in kinds:
        jobs.r2_put(job["prefix"] + travel.CASE_FILE[kind], travel.file_bytes(kind), "application/pdf")
