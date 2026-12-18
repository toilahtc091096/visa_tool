"""Case JSON -> drawFormA body for ImmD form 1003A (docs/hk_spec.md sections 7 and 8).

The server computes (not the AI): HK$ amounts, length of residence, declaration date,
phone without the leading 0, the short itinerary. Field names and fixed values follow the HAR.
"""
from __future__ import annotations

import copy
import os
from datetime import date, timedelta

from hk import address, immd_codes
from hk.models import HkCase, parse_date

DEFAULT_HKD_VND = 3370
NO_SPONSOR_REASON = "I pay for my own trip."
ITINERARY_MAX = 300
ADDRESS_LINE_MAX = 40          # ImmD shows 3 lines; keep each short


class FormError(Exception):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


def hkd_rate() -> float:
    try:
        return float(os.getenv("HKD_VND", "") or DEFAULT_HKD_VND)
    except ValueError:
        return DEFAULT_HKD_VND


def to_hkd(vnd: int | None, rate: float | None = None) -> str:
    """VND -> HK$ rounded to tens, as text ("" when unknown)."""
    if not vnd:
        return ""
    return str(int(round(vnd / (rate or hkd_rate()) / 10.0)) * 10)


def split_date(value: str) -> tuple[str, str, str]:
    d, m, y = value.split("/")
    return d, m, y


def years_months(since: date, today: date) -> tuple[str, str]:
    months = (today.year - since.year) * 12 + (today.month - since.month) - (1 if today.day < since.day else 0)
    months = max(0, months)
    return f"{min(months // 12, 99):02d}", f"{months % 12:02d}"


def full_name(surname: str, given: str) -> str:
    return f"{surname}, {given}".strip(", ")


def phone_digits(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit())
    if digits.startswith("84") and len(digits) > 10:
        digits = digits[2:]
    return digits.lstrip("0")


def wrap_address(text: str, width: int = ADDRESS_LINE_MAX) -> list[str]:
    """One address string -> up to 3 lines cut at commas / spaces."""
    lines, cur = [], ""
    for part in [p.strip() for p in text.replace(",", ", ").split(" ") if p.strip()]:
        nxt = f"{cur} {part}".strip()
        if len(nxt) > width and cur:
            lines.append(cur.rstrip(","))
            cur = part
        else:
            cur = nxt
    if cur:
        lines.append(cur.rstrip(","))
    return lines[:3] if len(lines) <= 3 else lines[:2] + [" ".join(lines[2:])]


def itinerary_text(case: HkCase) -> str:
    """<= 300 characters, the short form of the PDF itinerary (hk/itinerary.py)."""
    from hk import itinerary
    return itinerary.summary(case)[:ITINERARY_MAX]


def _addr(target: dict, lines: list[str]) -> None:
    lines = (lines + ["", "", ""])[:3]
    target["addrLine1"], target["addrLine2"], target["addrLine3"] = lines
    target["addrDisplay"] = "".join(lines)        # as the ImmD page sends it


def build_draw_body(case: HkCase, trn: str, alt_trn: str, supp_docs: list[dict],
                    today: date | None = None) -> dict:
    """drawFormA body. Raises FormError when a value does not fit the form."""
    today = today or date.today()
    errors: list[str] = []
    body = immd_codes.blank_form()
    f = body["form1003A"]
    a, j, t = case.applicant, case.job, case.trip

    # 1. personal particulars
    f["engGivenName"] = full_name(a.surname, a.given_names)
    f["engSurName"] = ""
    f["male"], f["female"] = a.sex == "M", a.sex == "F"
    f["dobDay"], f["dobMonth"], f["dobYear"] = split_date(a.dob)
    f["placeOfBirth"] = a.place_of_birth
    f["email"] = f["reEmail"] = a.email
    f["maritalStatus"] = a.marital
    f["maritalOther"] = a.marital_other.upper() if a.marital == "O" else ""
    f["nationality"] = immd_codes.nationality_code(a.nationality)
    if not f["nationality"]:
        errors.append(f"Quốc tịch không có trong danh sách ImmD: {a.nationality}")
    f["travelDocType"] = "P"
    f["travelDocNo"] = a.passport_no
    f["travelDocIssuePlace"] = a.passport_place
    f["travelDocIssueDay"], f["travelDocIssueMonth"], f["travelDocIssueYear"] = split_date(a.passport_issue)
    f["travelDocExpDay"], f["travelDocExpMonth"], f["travelDocExpYear"] = split_date(a.passport_expiry)
    f["tdIncluded"] = "N"
    _addr(f["presentAddress"], a.address_lines)
    f["contactNoCtryCd"] = a.phone_country
    f["contactNo"] = phone_digits(a.phone)
    f["currentDomicile"] = "VIET NAM"
    f["prCountry"] = "VIET NAM"
    f["residenceYear"], f["residenceMonth"] = years_months(parse_date(a.dob), today)
    f["occupation"] = j.occupation
    f["monthSalary"] = to_hkd(j.salary_vnd_avg)
    f["deposit"] = to_hkd(j.deposit_vnd)
    f["applicableIncome"] = not f["monthSalary"]     # "Not applicable" ticked when there is no amount
    f["depositIncome"] = not f["deposit"]
    f["employerName"] = j.employer_name
    _addr(f["employerAddress"], j.employer_address_lines)

    # 2. previous travel
    f["selectedvalueEntry"] = str(len(t.previous_hk))
    for i, e in enumerate(t.previous_hk, 1):
        f[f"entryDay{i}"], f[f"entryMonth{i}"], f[f"entryYear{i}"] = split_date(e.date)
        f[f"purpose{i}"] = e.purpose.upper()
    f["acquiredLand"] = "N"
    f["selectedvalueVisit"] = str(len(t.previous_visits))
    for i, v in enumerate(t.previous_visits, 1):
        f[f"visitDay{i}"], f[f"visitMonth{i}"], f[f"visitYear{i}"] = split_date(v.date)
        code = immd_codes.visit_country_code(v.country)
        if not code:
            errors.append(f"Nước đã đi không có trong danh sách ImmD: {v.country}")
        f[f"visitCountries{i}"] = code

    # 3. this trip
    f["proposedEntryDay"], f["proposedEntryMonth"], f["proposedEntryYear"] = split_date(t.entry_date)
    f["proposedDuration"] = f"{t.days:02d}"
    f["proposedDurationUnit"] = "Day"
    f["travelPurpose"] = "V"
    f["proposedNoVisit"] = t.journeys
    f["accommodation"] = t.accommodation
    if t.accommodation_adi:          # "Within Hong Kong": the address chosen in the address service
        f["accommodationAddress"] = address.standard_address(copy.deepcopy(t.accommodation_adi))
    else:                             # "Other Address": free text
        f["accommodationAddress"]["addrLine1"] = t.accommodation_address
        f["accommodationAddress"]["addrDisplay"] = t.accommodation_address
    f["flightInfoArr"] = t.flight_arr
    f["flightInfoDep"] = t.flight_dep

    # 4. leisure visit
    f["visitForLeisure"] = "Y"
    for k in ("visitForTransit", "visitForBusiness", "visitForFamilyVisit", "visitForOthers"):
        f[k] = "N"
    f["anyJoinedTour"] = "Y" if t.tour else "N"
    f["leisureItineraryInfo"] = itinerary_text(case)
    f["invitedCompany"] = "N"
    f["selectedvalueCompansion"] = str(len(t.companions))
    for i, c in enumerate(t.companions, 1):
        f[f"compEngSurName{i}"] = full_name(c.surname, c.given_names)
        f[f"compMale{i}"], f[f"compFemale{i}"] = c.sex == "M", c.sex == "F"
        f[f"compdobDay{i}"], f[f"compdobMonth{i}"], f[f"compdobYear{i}"] = split_date(c.dob)
        code = immd_codes.companion_country_code(c.nationality)
        if not code:
            errors.append(f"Quốc tịch người đi cùng không có trong danh sách ImmD: {c.nationality}")
        f[f"compCountries{i}"] = code
        f[f"compansionRelation{i}"] = c.relation

    # 5. sponsor, supplementary, declaration
    f["haveSponsor"] = "N"
    f["noInfoReason"] = NO_SPONSOR_REASON
    f["selectedvalue"] = "0"
    f["selectedvaluePerson"] = "-1"
    f["declaredby"] = "A"
    f["nameChanged"] = f["blockedHKEntry"] = f["refusedHKVisa"] = "N"
    f["dtDeclared"] = today.strftime("%d-%m-%Y")
    f["suppDocList"] = copy.deepcopy(supp_docs)

    body["trn"] = trn
    info = body["applicationInfo"]
    info["trn"], info["altTrn"], info["submissionEmail"] = trn, alt_trn, a.email

    errors += _too_long(f)
    if errors:
        raise FormError(errors)
    return body


def _too_long(f: dict) -> list[str]:
    errors = []
    for key, value in f.items():
        limit = immd_codes.max_length(key)
        if limit and isinstance(value, str) and len(value) > limit:
            errors.append(f"{key} dài {len(value)} ký tự, ImmD cho tối đa {limit}: {value[:30]}…")
    for key in ("presentAddress", "employerAddress"):
        for n in (1, 2, 3):
            line = f[key].get(f"addrLine{n}") or ""
            if len(line) > 60:
                errors.append(f"{key} dòng {n} quá dài ({len(line)} ký tự)")
    return errors


def warnings_for(case: HkCase, today: date | None = None) -> list[str]:
    """Shown to staff before running; they do not stop the run."""
    today = today or date.today()
    a, j, t = case.applicant, case.job, case.trip
    out = []
    entry = parse_date(t.entry_date)
    leave = entry + timedelta(days=t.days - 1)
    if parse_date(a.passport_expiry) < entry + timedelta(days=183):
        out.append(f"Hộ chiếu hết hạn {a.passport_expiry}, chưa đủ 6 tháng tính từ ngày đến {t.entry_date}")
    if entry <= today:
        out.append(f"Ngày đến {t.entry_date} không ở tương lai")
    if not j.salary_vnd_avg and not j.deposit_vnd:
        out.append("Không có lương và số dư: ô thu nhập / tiền gửi sẽ để Not applicable")
    if j.deposit_vnd is not None and j.deposit_vnd < 50_000_000:
        out.append(f"Số dư {j.deposit_vnd:,} VND dưới 50 triệu")
    if not t.flight_arr or not t.flight_dep:
        out.append("Thiếu thông tin chuyến bay đến / về")
    if leave < entry:
        out.append("Ngày về trước ngày đến")
    return out
