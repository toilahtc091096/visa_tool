"""Readable view of the form1003A body for /web/hk (docs/hk_spec.md 9.4): sections in the order of
the ImmD form, each row = Vietnamese label, label on ImmD, value as it will appear, ImmD field key.

Codes are turned back into words (VNM -> VIETNAM, M -> Married, S -> Single entry) so staff can
check the run without reading JSON. A row with an empty value that should not be empty has warn=True.
"""
from __future__ import annotations

from hk import immd_codes

YES_NO = {"Y": "Có", "N": "Không", True: "Có", False: "Không"}


def _name(list_name: str, code: str) -> str:
    for item in immd_codes.codes()[list_name]:
        if item["code"] == code:
            return item["name"].lstrip("- ").strip()
    return ""


def _radio(field: str, value: str) -> str:
    for o in immd_codes.codes()["radios"].get(field, []):
        if o["value"] == value:
            return o["label"]
    return ""


def _code(value: str, words: str) -> str:
    return f"{words} ({value})" if value and words else (value or "")


def _date(f: dict, d: str, m: str, y: str) -> str:
    parts = [f.get(d) or "", f.get(m) or "", f.get(y) or ""]
    return "/".join(parts) if all(parts) else ""


def _addr(a: dict) -> str:
    if a.get("addrFmt") == "S":
        return f"{a.get('addrDisplay') or ''} (Within Hong Kong)" if a.get("addrDisplay") else ""
    return "\n".join(x for x in (a.get("addrLine1"), a.get("addrLine2"), a.get("addrLine3")) if x)


def _row(label: str, immd: str, value, key: str, required: bool = True) -> dict:
    value = "" if value is None else str(value)
    return {"label": label, "immd": immd, "value": value, "key": key, "warn": required and not value.strip()}


def build(body: dict) -> list[dict]:
    f = body.get("form1003A", {})
    info = body.get("applicationInfo", {})
    sections = []

    # 1. personal particulars
    sex = "Nam (Male)" if f.get("male") else "Nữ (Female)" if f.get("female") else ""
    salary = "Not applicable" if f.get("applicableIncome") else f"HK$ {f.get('monthSalary')}"
    deposit = "Not applicable" if f.get("depositIncome") else f"HK$ {f.get('deposit')}"
    marital = _code(f.get("maritalStatus", ""), _radio("maritalStatus", f.get("maritalStatus", "")))
    if f.get("maritalStatus") == "O":
        marital += f": {f.get('maritalOther', '')}"
    sections.append({"title": "1. Thông tin người xin (Personal particulars)", "rows": [
        _row("Họ tên", "Name in English", f.get("engGivenName"), "engGivenName"),
        _row("Giới tính", "Sex", sex, "male / female"),
        _row("Ngày sinh", "Date of birth", _date(f, "dobDay", "dobMonth", "dobYear"), "dobDay/Month/Year"),
        _row("Nơi sinh", "Place of birth", f.get("placeOfBirth"), "placeOfBirth"),
        _row("Hôn nhân", "Marital status", marital, "maritalStatus"),
        _row("Quốc tịch", "Nationality", _code(f.get("nationality", ""), _name("nationality", f.get("nationality", ""))), "nationality"),
        _row("Loại giấy tờ", "Travel document type", "Hộ chiếu (P)" if f.get("travelDocType") == "P" else f.get("travelDocType"), "travelDocType"),
        _row("Số hộ chiếu", "Travel document number", f.get("travelDocNo"), "travelDocNo"),
        _row("Nơi cấp", "Place of issue", f.get("travelDocIssuePlace"), "travelDocIssuePlace"),
        _row("Ngày cấp", "Date of issue", _date(f, "travelDocIssueDay", "travelDocIssueMonth", "travelDocIssueYear"), "travelDocIssue*"),
        _row("Ngày hết hạn", "Date of expiry", _date(f, "travelDocExpDay", "travelDocExpMonth", "travelDocExpYear"), "travelDocExp*"),
        _row("Email (ImmD gửi thư về đây)", "E-mail address", f.get("email"), "email"),
        _row("Điện thoại", "Contact telephone number", " ".join(x for x in (f"+{f['contactNoCtryCd']}" if f.get("contactNoCtryCd") else "", f.get("contactNo") or "") if x), "contactNo"),
        _row("Địa chỉ hiện tại", "Present address", _addr(f.get("presentAddress", {})), "presentAddress"),
        _row("Nơi cư trú", "Current domicile", f.get("currentDomicile"), "currentDomicile"),
        _row("Đã cư trú", "Period of residence", f"{f.get('residenceYear', '')} năm {f.get('residenceMonth', '')} tháng", "residenceYear/Month"),
        _row("Nghề nghiệp", "Occupation", f.get("occupation"), "occupation"),
        _row("Lương tháng", "Monthly income (HK$)", salary, "monthSalary"),
        _row("Tiền gửi", "Deposit (HK$)", deposit, "deposit"),
        _row("Tên nơi làm việc", "Name of employer", f.get("employerName"), "employerName", required=False),
        _row("Địa chỉ nơi làm việc", "Address of employer", _addr(f.get("employerAddress", {})), "employerAddress", required=False),
    ]})

    # 2. previous travel
    rows = [_row("Số lần đã vào Hồng Kông", "Previous visits to Hong Kong", f.get("selectedvalueEntry", "0"), "selectedvalueEntry")]
    for i in range(1, int(f.get("selectedvalueEntry") or 0) + 1):
        rows.append(_row(f"  Lần {i}", "Date / purpose", f"{_date(f, f'entryDay{i}', f'entryMonth{i}', f'entryYear{i}')} · {f.get(f'purpose{i}', '')}", f"entry*{i}"))
    rows.append(_row("Có quyền cư trú nơi khác", "Acquired right of abode / land", YES_NO.get(f.get("acquiredLand"), ""), "acquiredLand"))
    rows.append(_row("Số nước đã đi (5 năm)", "Countries visited", f.get("selectedvalueVisit", "0"), "selectedvalueVisit"))
    for i in range(1, int(f.get("selectedvalueVisit") or 0) + 1):
        code = f.get(f"visitCountries{i}", "")
        rows.append(_row(f"  Chuyến {i}", "Date / country", f"{_date(f, f'visitDay{i}', f'visitMonth{i}', f'visitYear{i}')} · "
                         f"{_code(code, _name('visit_countries', code))}", f"visit*{i}"))
    sections.append({"title": "2. Đi lại trước đây (Previous travel)", "rows": rows})

    # 3. this trip
    no_visit = f.get("proposedNoVisit", "")
    sections.append({"title": "3. Chuyến đi này (Proposed visit)", "rows": [
        _row("Ngày đến dự kiến", "Proposed date of entry", _date(f, "proposedEntryDay", "proposedEntryMonth", "proposedEntryYear"), "proposedEntry*"),
        _row("Thời gian ở", "Proposed duration of stay", f"{f.get('proposedDuration', '')} ngày", "proposedDuration"),
        _row("Mục đích", "Purpose", _code(f.get("travelPurpose", ""), _radio("travelPurpose", f.get("travelPurpose", ""))), "travelPurpose"),
        _row("Số lần nhập cảnh", "Number of entries", _code(no_visit, _radio("proposedNoVisit", no_visit)), "proposedNoVisit"),
        _row("Nơi ở", "Accommodation", f.get("accommodation"), "accommodation"),
        _row("Địa chỉ nơi ở", "Address of accommodation", _addr(f.get("accommodationAddress", {})), "accommodationAddress"),
        _row("Chuyến bay đến", "Flight (arrival)", f.get("flightInfoArr"), "flightInfoArr"),
        _row("Chuyến bay về", "Flight (departure)", f.get("flightInfoDep"), "flightInfoDep"),
    ]})

    # 4. leisure visit, companions
    rows = [
        _row("Đi du lịch", "Visit for leisure", YES_NO.get(f.get("visitForLeisure"), ""), "visitForLeisure"),
        _row("Đi theo tour", "Joined a tour", YES_NO.get(f.get("anyJoinedTour"), ""), "anyJoinedTour"),
        _row(f"Lịch trình ({len(f.get('leisureItineraryInfo') or '')}/300 ký tự)", "Itinerary", f.get("leisureItineraryInfo"), "leisureItineraryInfo"),
        _row("Công ty mời", "Invited by a company", YES_NO.get(f.get("invitedCompany"), ""), "invitedCompany"),
        _row("Số người đi cùng", "Travel companions", f.get("selectedvalueCompansion", "0"), "selectedvalueCompansion"),
    ]
    for i in range(1, int(f.get("selectedvalueCompansion") or 0) + 1):
        sex_i = "Nam" if f.get(f"compMale{i}") else "Nữ" if f.get(f"compFemale{i}") else ""
        code = f.get(f"compCountries{i}", "")
        rows.append(_row(f"  Người {i}", "Name / sex / DOB / nationality / relation",
                         f"{f.get(f'compEngSurName{i}', '')} · {sex_i} · {_date(f, f'compdobDay{i}', f'compdobMonth{i}', f'compdobYear{i}')} · "
                         f"{_code(code, _name('companion_countries', code))} · {f.get(f'compansionRelation{i}', '')}", f"comp*{i}"))
    sections.append({"title": "4. Mục đích du lịch, người đi cùng (Leisure visit)", "rows": rows})

    # 5. sponsor, declaration
    sections.append({"title": "5. Bảo lãnh và cam đoan (Sponsor, declaration)", "rows": [
        _row("Có người bảo lãnh", "Sponsor", YES_NO.get(f.get("haveSponsor"), ""), "haveSponsor"),
        _row("Lý do không có bảo lãnh", "Reason", f.get("noInfoReason"), "noInfoReason", required=f.get("haveSponsor") == "N"),
        _row("Người khai", "Declared by", _code(f.get("declaredby", ""), _radio("declaredby", f.get("declaredby", ""))), "declaredby"),
        _row("Từng đổi tên / bị cấm vào HK / bị từ chối visa HK",
             "Name changed / refused entry / refused visa",
             " / ".join(YES_NO.get(f.get(k), "") for k in ("nameChanged", "blockedHKEntry", "refusedHKVisa")), "nameChanged …"),
        _row("Ngày khai", "Date of declaration", f.get("dtDeclared"), "dtDeclared"),
        _row("Chữ ký", "Signature", "Có (ảnh chữ ký của khách)" if f.get("signature") else "Gắn ở bước ký (signingFormA)", "signature", required=False),
    ]})

    # 6. files and numbers
    docs = f.get("suppDocList", [])
    sections.append({"title": "6. File đính kèm và số hồ sơ", "rows": [
        *[_row(f"  {d.get('docType', '')}", "Supporting document", d.get("filename"), "suppDocList", required=False) for d in docs],
        _row("Số file", "", str(len(docs)), "suppDocList"),
        _row("Số hồ sơ tạm (TRN)", "Transaction reference", "(dry run, chưa có phiên)" if set(body.get("trn") or "0") == {"0"} else body.get("trn"), "trn"),
        _row("Email nhận thông báo", "Submission e-mail", info.get("submissionEmail"), "applicationInfo.submissionEmail"),
    ]})
    return sections
