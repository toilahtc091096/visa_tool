import asyncio
import re
from datetime import date
import unicodedata
from typing import Any

from flows import run_flow
from visa_types import normalize_visa_type
from utils import date_util, load_authorization
from utils.person_name import join_person_name

DEFAULT_CASE: dict[str, Any] = {
    "authorization": "",
    "first_applyid": "",
    "is_update_info": False,
    "upload_config_keys": [],
    "province_city_code": "",
    "id_card_number": "",
    "passportNumber": "",
    "register_date": "",
    "visa_type": "L15",
    "apply_visa_validity": "",
    "inviterFamilyName": "",
    "inviterGivenName": "",
    "inviterIdCard": "",
    "inviterPhone": "",
    "inviteCompanyPhone": "",
    "inviteZipCode": "",
    "inviterProvincePinyin": "",
    "inviterCityPinyin": "",
    "inviterDistrictPinyin": "",
    "inviterAddress": "",
    "inviterRelation": "",
    "inviterName": "",
    "guarantorRelation": "",
    "guarantorNote": "",
    "phone": "",
    "email": "",
    "emergencyFamilyName": "",
    "emergencyGivenName": "",
    "emergencyRelationship": "",
    "emergencyPhone": "",
    "arrivalDate": "",
    "departureDate": "",
    "fixed_arrived": "",
    "fixed_departure": "",
    "inviteCompanyName": "",
    "company_address": "",
    "companyNameVi": "",
    "companyAddressUpperNoAccent": "",
    "companyPhone": "",
    "managerName": "",
    "work_from": "",
    "work_to": "",
    "employer_name": "",
    "employer_address": "",
    "employer_phone": "",
    "supervisor_name": "",
    "supervisor_mobile": "",
    "position": "",
    "duty": "",
    "name_of_institute": "",
    "diploma_degree": "",
    "major": "",
    "company_passport": "",
    "school_passport": "",
    "inviteSchoolName": "",
    "school_address": "",
    "family_passport": "",
    "passengers": [],
    "passport_type_code": "P",
    "entries_type": "S",
    "type_of_visa_sub_value": "I",
    "service_type": "N",
    "visa_duration": "",
    "arrivedChinaFlag": False,
    "ct08_province_city_code": "",
    "haveChinaVisaFlag": False,
    "old_visaType": "",
    "old_visaNumber": "",
    "old_issueDate": "",
    "old_issuePlace": "",
    "haveOtherVisaFlag": False,
    "old_otherVisas": [],
    "old_otherCountries": [],
    "guest_name": [],
    "ticket_names": [],
    "addition_adults": [],
    "addition_child": [],
    "children": [],
    "haveSpouseFlag": False,
    "haveChildFlag": False,
    "childFamilyName": "",
    "childGivenName": "",
    "childNationality": "",
    "childBirthDate": "",
    "fatherFamilyName": "",
    "fatherGivenName": "",
    "fatherNationality": "",
    "fatherBirthDate": "",
    "motherFamilyName": "",
    "motherGivenName": "",
    "motherNationality": "",
    "motherBirthDate": "",
    "familyName": "",
    "firstName": "",
    "nationalityCountry": "",
    "birthday": "",
    "birthCountry": "",
    "birthCity": "",
    "payName": "",
    "payMobile": "",
    "chinaResidenceLicenseFlag": False,
    # Chinese residence permit: number, issue date (yyyy-mm-dd), place (pinyin).
    "residenceLicenseNumber": "",
    "residence_issueDate": "",
    "residence_issuePlace": "",
    # S2 letter: inviter sex ("M"/"F") and birth date (yyyy-mm-dd) read by n8n
    # from smoi_ruot_* (the inviter's own document).
    "inviterSex": "",
    "inviterBirth": "",
    "collectFingerprintFlag": False,
    "is_private": False,
}


def _normalize_register_date(value: Any) -> date:
    if value in (None, ""):
        return date.today()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        y, m, d = map(int, value.split("-"))
        return date(y, m, d)
    return date.today()


def _normalize_province_city_code(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip().upper()
    return "".join(
        ch
        for ch in unicodedata.normalize("NFD", text)
        if unicodedata.category(ch) != "Mn"
    )


def _normalize_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(value)


def _normalize_upload_config_keys(value: Any) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, str):
        items = value.split(",")
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        return []
    return [str(item).strip().upper() for item in items if str(item).strip()]


def _normalize_name_list(value: Any) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        return []
    return [str(item).strip() for item in items if str(item).strip()]


def _normalize_children_list(value: Any) -> list[dict[str, Any]]:
    if value in (None, ""):
        return []
    if isinstance(value, dict):
        items = [value]
    elif isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        return []

    children: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        child_family = str(
            item.get("childFamilyName", item.get("familyName", "")) or ""
        ).strip()
        child_given = str(
            item.get("childGivenName", item.get("firstName", "")) or ""
        ).strip()
        child_nationality = str(
            item.get("childNationality", item.get("nationalityCountry", "")) or ""
        ).strip()
        child_birth_date = str(
            item.get("childBirthDate", item.get("birthday", "")) or ""
        ).strip()
        if not any([child_family, child_given, child_nationality, child_birth_date]):
            continue
        children.append(
            {
                "childFamilyName": child_family,
                "childGivenName": child_given,
                "childNationality": child_nationality,
                "childBirthDate": child_birth_date,
            }
        )
    return children


# Date fields of the /run body, sent to COVA as yyyy-mm-dd.
_DATE_FIELDS = (
    "fatherBirthDate",
    "motherBirthDate",
    "childBirthDate",
    "birthday",
    "old_issueDate",
    "residence_issueDate",
    "inviterBirth",
    "arrivalDate",
    "departureDate",
    "work_from",
    "work_to",
)


def _normalize_case_dates(data: dict[str, Any]) -> None:
    """Dates read by AI may come as "9 TH MAY 1955": rewrite them as yyyy-mm-dd
    (passengers: dd.mm.yyyy). Text that is not a date stays unchanged."""

    def fix(item: dict[str, Any], key: str, dotted: bool = False) -> None:
        value = item.get(key)
        if not isinstance(value, str) or not value.strip():
            return
        # Work dates may be year-month only (YYYY-MM)
        if key.startswith("work_") and re.fullmatch(r"\d{4}-\d{2}", value.strip()):
            return
        iso = date_util.to_iso_date(value)
        if iso:
            item[key] = ".".join(reversed(iso.split("-"))) if dotted else iso

    for key in _DATE_FIELDS:
        fix(data, key)
    for child in data["children"]:
        fix(child, "childBirthDate")
    passengers = data.get("passengers")
    if isinstance(passengers, list):
        data["passengers"] = [dict(p) if isinstance(p, dict) else p for p in passengers]
        for passenger in data["passengers"]:
            if isinstance(passenger, dict):
                fix(passenger, "birth_date_dd_mm_yyyy", dotted=True)
                fix(passenger, "expired_day_dd_mm_yyyy", dotted=True)


def build_case(case: dict[str, Any] | None = None) -> dict[str, Any]:
    merged = dict(DEFAULT_CASE)
    if case:
        merged.update(case)
    raw_visa_type = str(merged.get("visa_type", "") or "").strip().upper()
    raw_visa_duration = str(merged.get("visa_duration", "") or "").strip().upper()
    visa_type, visa_duration = normalize_visa_type(
        raw_visa_type,
        raw_visa_duration,
    )
    merged["visa_type_raw"] = raw_visa_type
    merged["visa_type"] = raw_visa_type or merged.get("visa_type", "")
    merged["visa_duration"] = raw_visa_duration or visa_duration
    merged["register_date"] = _normalize_register_date(merged.get("register_date"))
    merged["province_city_code"] = _normalize_province_city_code(
        merged.get("province_city_code")
    )
    merged["ct08_province_city_code"] = _normalize_province_city_code(
        merged.get("ct08_province_city_code")
    )
    merged["is_update_info"] = _normalize_bool(merged.get("is_update_info"))
    merged["upload_config_keys"] = _normalize_upload_config_keys(
        merged.get("upload_config_keys")
    )
    merged["children"] = _normalize_children_list(merged.get("children"))
    _normalize_case_dates(merged)
    if merged["children"]:
        first_child = merged["children"][0]
        if not str(merged.get("childFamilyName", "") or "").strip():
            merged["childFamilyName"] = first_child.get("childFamilyName", "")
        if not str(merged.get("childGivenName", "") or "").strip():
            merged["childGivenName"] = first_child.get("childGivenName", "")
        if not str(merged.get("childNationality", "") or "").strip():
            merged["childNationality"] = first_child.get("childNationality", "")
        if not str(merged.get("childBirthDate", "") or "").strip():
            merged["childBirthDate"] = first_child.get("childBirthDate", "")
        merged["haveChildFlag"] = True
    elif any(
        str(merged.get(key, "") or "").strip()
        for key in (
            "childFamilyName",
            "childGivenName",
            "childNationality",
            "childBirthDate",
        )
    ):
        merged["children"] = [
            {
                "childFamilyName": str(merged.get("childFamilyName", "") or "").strip(),
                "childGivenName": str(merged.get("childGivenName", "") or "").strip(),
                "childNationality": str(
                    merged.get("childNationality", "") or ""
                ).strip(),
                "childBirthDate": str(merged.get("childBirthDate", "") or "").strip(),
            }
        ]
        merged["haveChildFlag"] = True
    return merged


__all__ = ["run_flow", "main", "build_case", "DEFAULT_CASE"]


def main(
    case: dict[str, Any] | None = None,
    first_applyid: str | None = None,
    is_update_info: bool | None = None,
    upload_config_keys: list[str] | None = None,
    addition_adults: list[str] | None = None,
    addition_child: list[str] | None = None,
    apply_visa_validity: Any | None = None,
    inviterFamilyName: str = "",
    inviterGivenName: str = "",
    inviterIdCard: str = "",
    inviterPhone: str = "",
    inviteCompanyPhone: str = "",
    inviteZipCode: str = "",
    inviterProvincePinyin: str = "",
    inviterCityPinyin: str = "",
    inviterDistrictPinyin: str = "",
    inviterAddress: str = "",
    inviterRelation: str = "",
    inviterName: str = "",
    emergencyFamilyName: str = "",
    emergencyGivenName: str = "",
    emergencyRelationship: str = "",
    emergencyPhone: str = "",
    arrivalDate: str = "",
    departureDate: str = "",
    fixed_arrived: str | None = None,
    fixed_departure: str | None = None,
    visa_duration: str = "",
    inviteCompanyName: str = "",
    company_address: str = "",
    companyNameVi: str = "",
    companyAddressUpperNoAccent: str = "",
    companyPhone: str = "",
    managerName: str = "",
    work_from: str = "",
    work_to: str = "",
    employer_name: str = "",
    employer_address: str = "",
    employer_phone: str = "",
    supervisor_name: str = "",
    supervisor_mobile: str = "",
    position: str = "",
    duty: str = "",
    name_of_institute: str = "",
    diploma_degree: str = "",
    major: str = "",
    children: list[dict[str, Any]] | None = None,
    company_passport: str | None = None,
    school_passport: str | None = None,
    inviteSchoolName: str | None = None,
    school_address: str | None = None,
    family_passport: str | None = None,
    passengers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    data = build_case(case)
    if not str(data.get("authorization", "") or "").strip():
        data["authorization"] = load_authorization()
    if first_applyid is not None:
        data["first_applyid"] = str(first_applyid).strip()
    if is_update_info is not None:
        data["is_update_info"] = _normalize_bool(is_update_info)
    if upload_config_keys is not None:
        data["upload_config_keys"] = _normalize_upload_config_keys(upload_config_keys)
    if company_passport is not None:
        data["company_passport"] = str(company_passport).strip()
    if school_passport is not None:
        data["school_passport"] = str(school_passport).strip()
    if inviteSchoolName is not None:
        data["inviteSchoolName"] = str(inviteSchoolName).strip()
    if school_address is not None:
        data["school_address"] = str(school_address).strip()
    if family_passport is not None:
        data["family_passport"] = str(family_passport).strip()
    if passengers is not None:
        data["passengers"] = list(passengers)
    if fixed_arrived is not None:
        data["fixed_arrived"] = str(fixed_arrived).strip()
    if fixed_departure is not None:
        data["fixed_departure"] = str(fixed_departure).strip()
    if addition_adults is not None:
        data["addition_adults"] = _normalize_name_list(addition_adults)
    if addition_child is not None:
        data["addition_child"] = _normalize_name_list(addition_child)
    if apply_visa_validity is not None:
        data["apply_visa_validity"] = apply_visa_validity
    if inviterFamilyName:
        data["inviterFamilyName"] = str(inviterFamilyName).strip()
    if inviterGivenName:
        data["inviterGivenName"] = str(inviterGivenName).strip()
    if inviterIdCard:
        data["inviterIdCard"] = str(inviterIdCard).strip()
    if inviterPhone:
        data["inviterPhone"] = str(inviterPhone).strip()
    if inviteCompanyPhone:
        data["inviteCompanyPhone"] = str(inviteCompanyPhone).strip()
    if inviteZipCode:
        data["inviteZipCode"] = str(inviteZipCode).strip()
    if inviterProvincePinyin:
        data["inviterProvincePinyin"] = str(inviterProvincePinyin).strip()
    if inviterCityPinyin:
        data["inviterCityPinyin"] = str(inviterCityPinyin).strip()
    if inviterDistrictPinyin:
        data["inviterDistrictPinyin"] = str(inviterDistrictPinyin).strip()
    if inviterAddress:
        data["inviterAddress"] = str(inviterAddress).strip()
    if inviterRelation:
        data["inviterRelation"] = str(inviterRelation).strip()
    if inviterName:
        data["inviterName"] = str(inviterName).strip()
    elif not str(data.get("inviterName", "") or "").strip():
        data["inviterName"] = join_person_name(
            data.get("inviterFamilyName", ""), data.get("inviterGivenName", "")
        )
    if emergencyFamilyName:
        data["emergencyFamilyName"] = str(emergencyFamilyName).strip()
    if emergencyGivenName:
        data["emergencyGivenName"] = str(emergencyGivenName).strip()
    if emergencyRelationship:
        data["emergencyRelationship"] = str(emergencyRelationship).strip()
    if emergencyPhone:
        data["emergencyPhone"] = str(emergencyPhone).strip()
    if visa_duration not in (None, ""):
        data["visa_duration"] = str(visa_duration).strip().upper()
    return asyncio.run(
        run_flow(
            data["authorization"],
            data["visa_type"],
            data.get("visa_duration", ""),
            data["passport_type_code"],
            data["register_date"],
            data["guest_name"],
            data["ticket_names"],
            data["province_city_code"],
            data["id_card_number"],
            data["passportNumber"],
            data["entries_type"],
            data["type_of_visa_sub_value"],
            data["service_type"],
            data["haveSpouseFlag"],
            data["ct08_province_city_code"],
            data["haveChildFlag"],
            data["childFamilyName"],
            data["childGivenName"],
            data["childNationality"],
            data["childBirthDate"],
            data["fatherFamilyName"],
            data["fatherGivenName"],
            data["fatherNationality"],
            data["fatherBirthDate"],
            data["motherFamilyName"],
            data["motherGivenName"],
            data["motherNationality"],
            data["motherBirthDate"],
            data["arrivedChinaFlag"],
            data["haveChinaVisaFlag"],
            data["old_visaType"],
            data["old_visaNumber"],
            data["old_issueDate"],
            data["old_issuePlace"],
            data["haveOtherVisaFlag"],
            data["old_otherVisas"],
            data["old_otherCountries"],
            data["familyName"],
            data["firstName"],
            data["nationalityCountry"],
            data["birthday"],
            data["birthCountry"],
            data.get("birthCity", ""),
            data.get("birthCounty", ""),
            data.get("address", ""),
            data["payMobile"],
            data["payName"],
            data["first_applyid"],
            data["is_update_info"],
            data["upload_config_keys"],
            data["addition_adults"],
            data["addition_child"],
            data.get("chinaResidenceLicenseFlag", False),
            data.get("collectFingerprintFlag", False),
            data["is_private"],
            data["arrivalDate"],
            data["departureDate"],
            data["fixed_arrived"],
            data["fixed_departure"],
            data["inviteCompanyName"],
            data["company_address"],
            data["companyNameVi"],
            data["companyAddressUpperNoAccent"],
            data["companyPhone"],
            data["managerName"],
            data.get("work_from", ""),
            data.get("work_to", ""),
            data.get("employer_name", ""),
            data.get("employer_address", ""),
            data.get("employer_phone", ""),
            data.get("supervisor_name", ""),
            data.get("supervisor_mobile", ""),
            data.get("position", ""),
            data.get("duty", ""),
            data.get("name_of_institute", ""),
            data.get("diploma_degree", ""),
            data.get("major", ""),
            data.get("children", []),
            data["company_passport"],
            data.get("school_passport", ""),
            data.get("inviteSchoolName", ""),
            data.get("school_address", ""),
            data.get("family_passport", ""),
            data.get("passengers", []),
            apply_visa_validity=data.get("apply_visa_validity", None),
            inviterFamilyName=data.get("inviterFamilyName", ""),
            inviterGivenName=data.get("inviterGivenName", ""),
            inviterIdCard=data.get("inviterIdCard", ""),
            inviterPhone=data.get("inviterPhone", ""),
            inviteCompanyPhone=data.get("inviteCompanyPhone", ""),
            inviteZipCode=data.get("inviteZipCode", ""),
            inviterProvincePinyin=data.get("inviterProvincePinyin", ""),
            inviterCityPinyin=data.get("inviterCityPinyin", ""),
            inviterDistrictPinyin=data.get("inviterDistrictPinyin", ""),
            inviterAddress=data.get("inviterAddress", ""),
            inviterRelation=data.get("inviterRelation", ""),
            inviterName=data.get("inviterName", ""),
            guarantorRelation=data.get("guarantorRelation", ""),
            guarantorNote=data.get("guarantorNote", ""),
            phone=str(data.get("phone", "") or "").strip(),
            email=str(data.get("email", "") or "").strip(),
            emergencyFamilyName=data.get("emergencyFamilyName", ""),
            emergencyGivenName=data.get("emergencyGivenName", ""),
            emergencyRelationship=data.get("emergencyRelationship", ""),
            emergencyPhone=data.get("emergencyPhone", ""),
            residenceLicenseNumber=str(data.get("residenceLicenseNumber", "") or "").strip(),
            residence_issueDate=str(data.get("residence_issueDate", "") or "").strip(),
            residence_issuePlace=str(data.get("residence_issuePlace", "") or "").strip(),
            inviterSex=str(data.get("inviterSex", "") or "").strip(),
            inviterBirth=str(data.get("inviterBirth", "") or "").strip(),
        )
    )


if __name__ == "__main__":
    print(main())
