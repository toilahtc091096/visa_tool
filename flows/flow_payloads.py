import re
import os
import random
import unicodedata
from datetime import date
from typing import Any, Dict
from utils import date_util, log_event, mobile_utils
from utils.person_name import join_person_name
from dataclasses import asdict, dataclass, is_dataclass
from constants import (
    RETIRED_JOB_TYPE,
    RETIRED_NOT_APPLY_REMARK,
    APPLY_VISA_VALIDITY,
    DEFAULT_EMBASSY,
    DEFAULT_LANG,
    ENTRIES_TYPE,
    JOB_TYPE_BY_LABEL,
    PREFER_JOB_TYPE,
    SELF_EMPLOYED_JOB_DESCS,
    SELF_EMPLOYED_NOT_APPLY_REMARK,
    EDUCATION_NOT_APPLY_REMARK,
    REGION,
    REGION_SOUTH,
    CHILD_STUDENT_MAX_AGE,
    CHILD_WORKING_JOB_TYPES,
    SPOUSE_JOB_TYPES,
    SERVICE_TYPE_NORMAL_EXPRESS,
    VIETNAMESE_NAMES,
    VISA_TYPE_VALUE,
    EDUCATION_DEGREE_TYPE,
    EDUCATION_HIGH_SCHOOL_DEGREE,
    EDUCATION_HIGH_SCHOOL_MIN_AGE,
    EDUCATION_HIGH_SCHOOL_NAMES,
    EDUCATION_HIGH_SCHOOL_RATIO,
    EDUCATION_UNIVERSITY_SCHOOL_NAMES,
    FAMILY_DEFAULT_PHONE,
    FAMILY_FATHER_NOT_APPLY_REMARK,
    FAMILY_PARENT_RELATION_MOTHER,
    TRAVEL_EMERGENCY_RELATION,
    TRAVEL_EMERGENCY_RELATION_MANAGER,
    TRAVEL_PAY_FOR_SELF,
    TRAVEL_PAY_FOR_OTHER,
    ALLOWED_CHINA_VISA_TYPES,
    CHINA_RESIDENCE_PERMIT_VISA_TYPE,
    L_15_HOTEL_INFO,
    MALE_VIETNAMESE_NAMES,
    FEMALE_VIETNAMESE_NAMES,
    FAMILY_PARENT_RELATION_FATHER,
    GIVEN_MALE_VIETNAMESE_NAMES,
    VIETNAM_ADMIN,
    L_30_HOTEL_INFO,
    PASSPORT_SYMBOL_MAP,
    PASSPORT_TYPE_CODE,
    UNDER_18_HOTEL_INFO,
    EMERGENCY_RELATION_FATHER,
    EMERGENCY_RELATION_MOTHER,
    EMERGENCY_CONTACT_EMAIL,
    EMERGENCY_CONTACT_NAME,
    EMERGENCY_CONTACT_PHONE,
    EMERGENCY_CONTACT_RELATION,
    INVITER_RELATION_FIANCE,
    INVITER_RELATION_ZH_SOUTH,
    VIETNAMESE_COMPANY_NAMES,
    cityzen_status,
)
from models import (
    ApplyInfoProfile,
    EducationInfoProfile,
    FamilyInfoProfile,
    PassportOCRData,
    PassportOCRResult,
    PersonInfoProfile,
    PreviousTravelInfoProfile,
    TravelInfoProfile,
    WorkInfoProfile,
    UploadMaterialBody,
    OtherInformationProfile,
    OtherInfoItem,
    ContactInfoProfile,
    WorkExperienceItem,
    EducationExperienceItem,
    PersonInfoData,
)


def _normalize_ascii_upper(value: str) -> str:
    if not value:
        return ""
    normalized = unicodedata.normalize("NFD", value.upper())
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")


def form_inviter_relation(value: Any) -> str:
    """Inviter relation for the COVA form. South: Vietnamese label -> Chinese
    (INVITER_RELATION_ZH_SOUTH). North and unknown labels are sent as given."""
    text = str(value or "").strip()
    if REGION != REGION_SOUTH or not text:
        return text
    key = " ".join(_normalize_ascii_upper(text).replace("Đ", "D").lower().split())
    return INVITER_RELATION_ZH_SOUTH.get(key, text)


def full_name_from_ocr(ocr_data: PassportOCRResult) -> str:
    ocr = ocr_data.Response.Data
    return " ".join(
        filter(
            None,
            [
                ocr.passportFirstName if ocr else None,
                ocr.passportFamilyName if ocr else None,
            ],
        )
    )


def vietnamese_name_from_ocr(ocr_data: PassportOCRResult) -> str:
    ocr = ocr_data.Response.Data
    return " ".join(
        filter(
            None,
            [
                ocr.passportFamilyName if ocr else None,
                ocr.passportFirstName if ocr else None,
            ],
        )
    )


def build_person_profile(
    applyid: str,
    ocr: PassportOCRData | None,
    province_city_code: str,
    id_card_number: str,
    passport_type_code: str,
    haveSpouseFlag: bool,
    fileId: str,
    personInfoData: PersonInfoData | None,
) -> PersonInfoProfile:
    photo_path = getattr(personInfoData, "photoPath", None)
    photo_url = getattr(personInfoData, "photoUrl", None)
    photo_detection_result = getattr(personInfoData, "photoDetectionResult", None)
    passport_path = getattr(personInfoData, "passportPath", None)
    passport_url = getattr(personInfoData, "passportUrl", None)
    if passport_path is None or passport_path == "":
        passport_path = fileId
    person_json: dict[str, Any] = {
        "applyid": applyid,
        "childrenFlag": False,
        "applyCountry": "",
        "finishedStep": 9,
        "embassy": DEFAULT_EMBASSY,
        "tempSaveFlag": False,
        "userId": "",
        "birthplaceCounty": "",
        "joinNationalityDate": "",
        "otherName": "",
        "formerName": "",
        "chineseName": "",
        "otherSpecify": "",
        "haveOtherNationalityFlag": False,
        "notApplyItems": [],
        "otherNationals": [],
        "havePermanentFlag": False,
        "haveFormerNationalityFlag": False,
        "permanentCountries": "",
        "formerNationals": [],
        "issueUnit": "",
        "issueDate": "",
        "lostPassportFlag": False,
        "lostPassports": [],
        "localName": "",
        "lang": DEFAULT_LANG,
        "otherPassportinfo": "",
        "birthday": ocr.dateOfBirth if ocr else None,
        "birthplaceCountry": ocr.issuingCountry if ocr else None,
        "passportFamilyName": ocr.passportFamilyName if ocr else None,
        "passportFirstName": ocr.passportFirstName if ocr else None,
        "gender": ocr.sex if ocr else None,
        "nationalityCountry": ocr.nationality if ocr else None,
        "passportNumber": ocr.passportNumber if ocr else None,
        "expirationDate": ocr.dateOfExpiration if ocr else None,
        "issueCountry": ocr.issuingCountry if ocr else None,
        "maritalStatus": "706001" if haveSpouseFlag else "706003",
        "passport": get_passport_code(passport_type_code),
        "issuePlace": random.choice(["CQLXNC", "CUC QUAN LY XNC"]),
        "photoPath": photo_path,
        "photoUrl": photo_url,
        "passportPath": passport_path,
        "photoDetectionResult": photo_detection_result,
        "passportUrl": passport_url,
        "birthplaceProvince": province_city_code,
        "birthplaceCity": province_city_code,
        "nationalityIdcard": id_card_number,
    }
    return PersonInfoProfile.from_dict(person_json)


S2_MARRIAGE_SUB_VALUE = "SPM"
S2_MARRIAGE_PERSONAL_MATTERS = "登记结婚"  # South
S2_MARRIAGE_PERSONAL_MATTERS_NORTH = "DI DANG KY KET HON"


def s2_marriage(visa_type: str, inviter_relation: Any) -> bool:
    """Both regions: S2 whose inviter is the fiance (inviterRelation "CHONG SAP
    CUOI", constants.INVITER_RELATION_FIANCE) - the trip is to get married."""
    if str(visa_type or "").strip().upper() != "S2":
        return False
    key = " ".join(_normalize_ascii_upper(str(inviter_relation or "")).replace("Đ", "D").lower().split())
    return key in INVITER_RELATION_FIANCE


def build_apply_info_profile(
    applyid: str,
    first_letter_visa_type: str,
    last_letter_visa_type: str,
    entries_type: str,
    type_of_visa_sub_value: str,
    service_type: str,
    apply_visa_validity: Any = None,
    inviter_family_name: str = "",
    inviter_given_name: str = "",
    inviter_id_card: str = "",
    inviter_relation: str = "",
) -> ApplyInfoProfile:
    personal_matters = ""
    if s2_marriage(first_letter_visa_type, inviter_relation):
        # S2 to get married (inviter = fiance), both regions: "B. other private
        # matters" (SPM, 710021), personal matter 登记结婚 (South) /
        # "DI DANG KY KET HON" (North); the rest as for any S2.
        type_of_visa_sub_value = S2_MARRIAGE_SUB_VALUE
        personal_matters = (
            S2_MARRIAGE_PERSONAL_MATTERS
            if REGION == REGION_SOUTH
            else S2_MARRIAGE_PERSONAL_MATTERS_NORTH
        )
    visa_sub = VISA_TYPE_VALUE.get(first_letter_visa_type, {}).get(
        type_of_visa_sub_value, {}
    )
    if apply_visa_validity in (None, ""):
        # Prefer the request body value when it exists; only use the constant as fallback.
        resolved_apply_visa_validity = APPLY_VISA_VALIDITY.get(first_letter_visa_type)
    else:
        try:
            resolved_apply_visa_validity = int(str(apply_visa_validity).strip())
        except (TypeError, ValueError):
            resolved_apply_visa_validity = apply_visa_validity
    apply_info_json: dict[str, Any] = {
        "travelAgencyLicenseNo": "",
        "finishedStep": 9,
        "embassy": DEFAULT_EMBASSY,
        "applyCountry": "",
        "tempSaveFlag": False,
        "userId": "",
        "applyid": applyid,
        "notApplyItems": [],
        "groupVisaFlag": True,
        "lang": DEFAULT_LANG,
        "applyReason": {
            "missionName": "",
            "name": join_person_name(inviter_family_name, inviter_given_name),
            "newPredecessorFlag": False,
            "otherSpecify": "",
            "personalMatters": personal_matters,
            "predecessorName": "",
            "relation": form_inviter_relation(inviter_relation),
            "residencePermit": str(inviter_id_card or "").strip(),
            "residentName": "",
            "talentProgrammeName": "",
            "travelAgencyLicenseNo": "",
            "travelAgencyName": "",
        },
        "applyVisaValidity": resolved_apply_visa_validity,
        "applyMaxStayDays": last_letter_visa_type,
        "applyVisaTimes": ENTRIES_TYPE.get(entries_type, {}),
        "visaType": visa_sub.get("visaType"),
        "visaPurpose": visa_sub.get("visaPurpose"),
        "serviceType": SERVICE_TYPE_NORMAL_EXPRESS.get(service_type, {}),
    }
    return ApplyInfoProfile.from_dict(apply_info_json)


def _work_experience_entry(
    begin_date: str,
    end_date: str,
    province_city_code: str,
    job_position: str,
    job_duty: str,
    job_name: str | None = None,
    job_addr: str | None = None,
    job_tel: str | None = None,
    supervisor_name: str | None = None,
    supervisor_tel: str | None = None,
) -> dict[str, Any]:
    return {
        "sort": "1",
        "beginDate": begin_date,
        "endDate": end_date,
        "jobName": job_name or random.choice(VIETNAMESE_COMPANY_NAMES).upper(),
        "jobAddr": job_addr or province_city_code,
        "jobTel": job_tel or mobile_utils.generate_job_tel(),
        "jobPosition": job_position,
        "jobDuty": job_duty,
        "supervisorName": supervisor_name or random.choice(VIETNAMESE_NAMES).upper(),
        "supervisorTel": supervisor_tel or mobile_utils.generate_supervisor_tel(),
    }


def build_work_info_profile(
    applyid: str,
    register_date: date,
    province_city_code: str,
    job_type: str = "",
    experiences: list[WorkExperienceItem] = [],
    is_under_18: bool = False,
    profile=None,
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
    is_retired: bool = False,
) -> WorkInfoProfile:
    def _normalize_ascii_upper(value: str) -> str:
        if not value:
            return ""
        normalized = unicodedata.normalize("NFD", value.upper())
        return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")

    def _build_company_job_name(value: str) -> str:
        text = _normalize_ascii_upper(value)
        if not text:
            return ""
        text = text.replace("(VIET NAM)", "").replace("(VIETNAM)", "")
        text = text.replace("CONG TY", "CT")
        text = " ".join(text.replace("(", " ").replace(")", " ").split())
        return text.strip()

    # A single configured job type may be supplied as a plain string. Calling
    # random.choice() on that string would select one character (for example,
    # "B") instead of the complete job-type label.
    if isinstance(PREFER_JOB_TYPE, str):
        job_type_label = PREFER_JOB_TYPE
    else:
        job_type_label = random.choice(PREFER_JOB_TYPE)
    work_begin_date = date_util.work_experience_begin_date(register_date)
    work_end_date = date_util.work_experience_end_date()
    works_at_inviting_company = bool(profile and profile.works_at_inviting_company)
    if profile and profile.job_type_label:
        job_type_label = profile.job_type_label
    if is_under_18:
        job_type_label = "Student"
    job_type_code = JOB_TYPE_BY_LABEL[job_type_label]
    job_desc = random.choice(SELF_EMPLOYED_JOB_DESCS)

    has_custom_work = any(
        str(value or "").strip()
        for value in (
            work_from,
            work_to,
            employer_name,
            employer_address,
            employer_phone,
            supervisor_name,
            supervisor_mobile,
            position,
            duty,
        )
    )

    if has_custom_work:
        not_apply_items = []
        work_experience = [
            _work_experience_entry(
                # no date after the current month (e.g. a contract end 2027-10-05 -> 2026-11)
                date_util.not_after_current_month(str(work_from or work_begin_date).strip() or work_begin_date),
                date_util.not_after_current_month(str(work_to or work_end_date).strip() or work_end_date),
                _normalize_ascii_upper(employer_address) or province_city_code,
                _normalize_ascii_upper(position) or "NHAN VIEN",
                _normalize_ascii_upper(duty) or "NHAN VIEN",
                job_name=_normalize_ascii_upper(employer_name),
                job_addr=_normalize_ascii_upper(employer_address) or province_city_code,
                job_tel=str(employer_phone or "").strip()
                or mobile_utils.generate_job_tel(),
                supervisor_name=_normalize_ascii_upper(supervisor_name),
                supervisor_tel=str(supervisor_mobile or "").strip()
                or mobile_utils.generate_supervisor_tel(),
            )
        ]
    elif job_type_label == "Unemployed":
        not_apply_items = [
            {
                "notApplyCode": "workExperience",
                "remark": "CONG VIEC TU DO",
            }
        ]
        work_experience: list[dict[str, Any]] = []
    elif works_at_inviting_company:
        not_apply_items = []
        work_experience = [
            _work_experience_entry(
                work_begin_date,
                work_end_date,
                companyAddressUpperNoAccent or province_city_code,
                _normalize_ascii_upper(position) or "NHAN VIEN",
                _normalize_ascii_upper(duty) or "NHAN VIEN",
                job_name=_build_company_job_name(companyNameVi),
                job_addr=companyAddressUpperNoAccent or province_city_code,
                job_tel=companyPhone,
                supervisor_name=_normalize_ascii_upper(managerName),
                supervisor_tel=companyPhone,
            )
        ]
    elif job_type_label == "Self-employed":
        not_apply_items = []
        work_experience = [
            _work_experience_entry(
                work_begin_date,
                work_end_date,
                province_city_code,
                job_desc,
                job_desc,
            )
        ]
    elif job_type_label == "Student":
        work_experience: list[dict[str, Any]] = []
        not_apply_items = [
            {
                "notApplyCode": "workExperience",
                "remark": "CHUA DI LAM",
            }
        ]
    else:
        not_apply_items = []
        work_experience = [
            _work_experience_entry(
                work_begin_date,
                work_end_date,
                province_city_code,
                job_desc,
                job_desc,
            )
        ]
    we_src = []
    if has_custom_work:
        we_src = work_experience
    elif works_at_inviting_company:
        we_src = work_experience
    elif experiences != []:
        for experience in experiences:
            experience.endDate = work_end_date
            we_src = experiences if experiences != [] else work_experience
    else:
        we_src = work_experience
    if is_under_18:
        work_experience: list[dict[str, Any]] = []
        not_apply_items = [
            {
                "notApplyCode": "workExperience",
                "remark": "CHUA DI LAM",
            }
        ]
    elif is_retired and not has_custom_work:
        we_src = []
        not_apply_items = [
            {
                "notApplyCode": "workExperience",
                "remark": RETIRED_NOT_APPLY_REMARK,
            }
        ]
        job_type = RETIRED_JOB_TYPE

    work_info_json: dict[str, Any] = {
        "applyCountry": "",
        "finishedStep": 9,
        "embassy": DEFAULT_EMBASSY,
        "tempSaveFlag": False,
        "userId": "",
        "otherSpecify": "",
        "d3": False,
        "annualIncome": "",
        "currency": "",
        "notApplyItems": not_apply_items,
        "workExperience": [_to_dict(i) for i in (we_src or [])],
        "applyid": applyid,
        "lang": DEFAULT_LANG,
        "jobType": job_type if job_type != "" else job_type_code,
    }
    return WorkInfoProfile.from_dict(work_info_json)


def build_south_work_info_without_input(
    applyid: str,
    job_type: str = "",
    experiences: list[Any] | None = None,
    old_not_apply_items: list[Any] | None = None,
) -> WorkInfoProfile:
    """South only, when the request gives no work: reuse the approved previous
    visa (job type, experiences, notApplyItems); without one, self-employed
    with no work experience ("KINH DOANH TU DO")."""
    work_end_date = date_util.work_experience_end_date()
    work_experience = list(experiences or [])
    for experience in work_experience:
        experience.endDate = work_end_date
    not_apply_items = [_to_dict(item) for item in (old_not_apply_items or [])]
    if not work_experience and not not_apply_items:
        not_apply_items = [
            {"notApplyCode": "workExperience", "remark": SELF_EMPLOYED_NOT_APPLY_REMARK}
        ]
    return WorkInfoProfile.from_dict(
        {
            "applyCountry": "",
            "finishedStep": 9,
            "embassy": DEFAULT_EMBASSY,
            "tempSaveFlag": False,
            "userId": "",
            "otherSpecify": "",
            "d3": False,
            "annualIncome": "",
            "currency": "",
            "notApplyItems": not_apply_items,
            "workExperience": [_to_dict(i) for i in work_experience],
            "applyid": applyid,
            "lang": DEFAULT_LANG,
            "jobType": job_type or JOB_TYPE_BY_LABEL["Self-employed"],
        }
    )


def _to_dict(x: Any) -> dict[str, Any]:
    if isinstance(x, dict):
        return x
    if is_dataclass(x):
        return asdict(x)
    # fallback: object có attribute
    return dict(vars(x))


def _age_on(birth_date: date | None, today: date) -> int | None:
    if birth_date is None:
        return None
    return (
        today.year
        - birth_date.year
        - ((today.month, today.day) < (birth_date.month, birth_date.day))
    )


def _education_experience_entry(
    province_city_code: str, birth_date: date | None = None
) -> dict[str, Any]:
    _, degree_code, degree_label = random.choice(EDUCATION_DEGREE_TYPE)
    school_names = EDUCATION_UNIVERSITY_SCHOOL_NAMES
    # Older applicants: mostly THPT (both regions). The extra random draw only
    # happens for them, so younger applicants keep the same random sequence.
    age = _age_on(birth_date, date.today())
    if (
        age is not None
        and age >= EDUCATION_HIGH_SCHOOL_MIN_AGE
        and random.random() < EDUCATION_HIGH_SCHOOL_RATIO
    ):
        _, degree_code, degree_label = EDUCATION_HIGH_SCHOOL_DEGREE
        school_names = EDUCATION_HIGH_SCHOOL_NAMES
    base_entry = {
        "sort": "1",
        "beginDate": "",
        "endDate": "",
        "schoolAddr": "",
        "highestDegree": degree_code,
        "specialty": degree_label,
    }
    school_name = random.choice(school_names)
    return {
        **base_entry,
        "schoolName": school_name,
    }


_UNIVERSITY_PREFIXES = ("DAI HOC", "HOC VIEN")


def _fix_old_education_degree(entry: Any) -> dict[str, Any]:
    """Old applications made between 2026-08-03 and 2026-09-03 saved a
    university with the THPT code (714003). Put the university code back."""
    item = dict(_to_dict(entry))
    school = str(item.get("schoolName") or "").strip().upper()
    specialty = str(item.get("specialty") or "").strip().upper()
    if str(item.get("highestDegree") or "") == EDUCATION_HIGH_SCHOOL_DEGREE[1] and (
        specialty == "DAI HOC" or school.startswith(_UNIVERSITY_PREFIXES)
    ):
        item["highestDegree"] = EDUCATION_DEGREE_TYPE[0][1]
    return item


def build_education_info_profile(
    applyid: str,
    province_city_code: str,
    educationExperience: list[EducationExperienceItem],
    is_under_18: bool = False,
    name_of_institute: str = "",
    diploma_degree: str = "",
    major: str = "",
    birth_date: date | None = None,
) -> EducationInfoProfile:
    has_custom_education = any(
        str(value or "").strip() for value in (name_of_institute, diploma_degree, major)
    )

    we_src = []
    not_apply_items = []
    if is_under_18:
        we_src = []
        not_apply_items = [
            {
                "notApplyCode": "educationExperience",
                "remark": "CON NHO",
            }
        ]

    if has_custom_education:
        we_src = [
            {
                "sort": "1",
                "beginDate": "",
                "endDate": "",
                "schoolName": name_of_institute.strip(),
                "schoolAddr": "",
                "highestDegree": diploma_degree.strip(),
                "specialty": major.strip(),
            }
        ]
    else:
        we_src = [_fix_old_education_degree(i) for i in educationExperience] or [
            _education_experience_entry(province_city_code, birth_date)
        ]

    education_json: dict[str, Any] = {
        "applyCountry": "",
        "finishedStep": 9,
        "embassy": DEFAULT_EMBASSY,
        "tempSaveFlag": False,
        "userId": "",
        "language": "",
        "notApplyItems": not_apply_items if not has_custom_education else [],
        "educationExperience": [_to_dict(i) for i in (we_src or [])],
        "applyid": applyid,
        "lang": DEFAULT_LANG,
    }
    return EducationInfoProfile.from_dict(education_json)


def build_south_education_info_without_input(
    applyid: str,
    educationExperience: list[Any] | None = None,
    old_not_apply_items: list[Any] | None = None,
) -> EducationInfoProfile:
    """South only, when the request gives no education: reuse the approved
    previous visa (educationExperience, notApplyItems); without one, no
    education experience with remark "DAI HOC"."""
    education_experience = [
        _fix_old_education_degree(i) for i in (educationExperience or [])
    ]
    not_apply_items = [_to_dict(item) for item in (old_not_apply_items or [])]
    if not education_experience and not not_apply_items:
        not_apply_items = [
            {
                "notApplyCode": "educationExperience",
                "remark": EDUCATION_NOT_APPLY_REMARK,
            }
        ]
    return EducationInfoProfile.from_dict(
        {
            "applyCountry": "",
            "finishedStep": 9,
            "embassy": DEFAULT_EMBASSY,
            "tempSaveFlag": False,
            "userId": "",
            "language": "",
            "notApplyItems": not_apply_items,
            "educationExperience": education_experience,
            "applyid": applyid,
            "lang": DEFAULT_LANG,
        }
    )


def _parent_birthday(main_account_birth_date: date) -> str:
    years_before = random.randint(20, 25)
    year = main_account_birth_date.year - years_before
    month = random.randint(1, 12)
    day = random.randint(1, 28)
    return date_util.iso_date_str(date(year, month, day))


def _empty_spouse_entry() -> dict[str, Any]:
    return {
        "sort": "1",
        "familyName": "",
        "firstName": "",
        "nationalityCountry": "",
        "profession": "",
        "otherSpecify": "",
        "birthCountry": "",
        "birthCity": "",
        "birthday": "",
        "address": "",
    }


def _infor_spouse_entry(
    spouseFamilyName: str = "",
    spouseFirstName: str = "",
    spouseNationalityCountry: str = "",
    spouseBirthday: str = "",
    spouseBirthCountry: str = "",
    spouseBirthCity: str = "",
    spouseBirthCounty: str = "",
    spouseAddress: str = "",
) -> dict[str, Any]:
    entry = {
        "sort": "1",
        "familyName": spouseFamilyName,
        "firstName": spouseFirstName,
        "nationalityCountry": spouseNationalityCountry,
        "birthday": spouseBirthday,
        "profession": "",
        "otherSpecify": "",
        "birthCountry": spouseBirthCountry,
        "birthCity": spouseBirthCity,
        "birthCounty": spouseBirthCounty,
        "address": spouseAddress,
    }
    # birthCounty exists only for a spouse born in China (CHN). For anyone else
    # (e.g. a Vietnamese spouse) COVA's SaveFamilyInfo refuses the extra field.
    if str(spouseBirthCountry or "").strip().upper() != "CHN":
        entry.pop("birthCounty")
    return entry


def _order_spouse_fields(spouse: Any) -> dict[str, Any]:
    """Put spouse properties in the order expected by SaveFamilyInfo."""
    source = _to_dict(spouse)
    field_order = (
        "sort",
        "familyName",
        "firstName",
        "nationalityCountry",
        "profession",
        "otherSpecify",
        "birthday",
        "birthCountry",
        "birthCity",
        "birthCounty",
        "address",
    )
    ordered = {field: source[field] for field in field_order if field in source}
    ordered.update(
        {field: value for field, value in source.items() if field not in ordered}
    )
    return ordered


def _child_entry(
    childFamilyName: str = "",
    childGivenName: str = "",
    childNationality: str = "",
    childBirthDate: str = "",
) -> dict[str, Any]:
    return {
        "tt1": False,
        "tt2": "",
        "familyName": childFamilyName.upper(),
        "firstName": childGivenName.upper(),
        "nationalityCountry": childNationality.upper(),
        "profession": "",
        "address": "",
        "birthday": childBirthDate.upper(),
        "dd2": "",
        "dd3": "",
        "country": "",
        "province": "",
        "city": "",
        "county": "",
        "statusInChina": "",
        "statusInChinaDetail": "",
        "inChinaFlag": None,
        "sort": 1,
    }


def _child_profession(birthday: str, current: str = "") -> str:
    """Job type of a child (both regions): Student up to CHILD_STUDENT_MAX_AGE
    or when the birthday is unknown, otherwise Businessperson / Company employee
    (an old value among those two is kept)."""
    student = JOB_TYPE_BY_LABEL["Student"]
    working = tuple(JOB_TYPE_BY_LABEL[label] for label in CHILD_WORKING_JOB_TYPES)
    birth_date = date_util.parse_date(str(birthday or "").strip()) if birthday else None
    if birth_date is None:
        return student
    if _age_on(birth_date, date.today()) <= CHILD_STUDENT_MAX_AGE:
        return student
    return current if current in working else random.choice(working)


def _with_child_profession(child: dict[str, Any]) -> dict[str, Any]:
    child["profession"] = _child_profession(
        child.get("birthday", ""), str(child.get("profession", "") or "")
    )
    return child


def _with_spouse_defaults(
    spouse: dict[str, Any], street_addr: str, own_address: str = ""
) -> dict[str, Any]:
    """Spouse (both regions): lives with the applicant (same address as
    streetAddr) and is a company employee or self-employed (an old value among
    those two is kept). An empty spouse slot (no spouse) is left as is.

    A Chinese spouse (nationalityCountry CHN) keeps their own address
    (input `address`, else the old one) instead of streetAddr."""
    if not (str(spouse.get("familyName") or "").strip() or str(spouse.get("firstName") or "").strip()):
        return spouse
    is_chinese = str(spouse.get("nationalityCountry") or "").strip().upper() == "CHN"
    chinese_address = (
        str(own_address or "").strip() or str(spouse.get("address") or "").strip()
    )
    if is_chinese and chinese_address:
        spouse["address"] = chinese_address
    else:
        spouse["address"] = street_addr
    allowed = tuple(JOB_TYPE_BY_LABEL[label] for label in SPOUSE_JOB_TYPES)
    current = str(spouse.get("profession", "") or "")
    spouse["profession"] = current if current in allowed else random.choice(allowed)
    return spouse


def _relative_entry(
    inviterFamilyName: str = "",
    inviterGivenName: str = "",
    inviterRelation: str = "",
) -> dict[str, Any]:
    return {
        "sort": "1",
        "familyName": inviterFamilyName,
        "firstName": inviterGivenName,
        "relation": form_inviter_relation(inviterRelation),
        "address": "",
        "statusInChina": cityzen_status,
        "statusInChinaDetail": "",
    }


def build_family_info_profile(
    applyid: str,
    province_city_code: str,
    main_account_birth_date: date,
    family_nationality: str,
    haveSpouseFlag: bool,
    is_under_18: bool,
    is_over_50: bool,
    spouseFamilyName: str = "",
    spouseFirstName: str = "",
    spouseNationalityCountry: str = "",
    spouseBirthday: str = "",
    spouseBirthCountry: str = "",
    spouseBirthCity: str = "",
    spouseBirthCounty: str = "",
    spouseAddress: str = "",
    haveChildFlag: bool = False,
    childFamilyName: str = "",
    childGivenName: str = "",
    childNationality: str = "",
    childBirthDate: str = "",
    children: list[dict[str, Any]] | None = None,
    fatherFamilyName: str = "",
    fatherGivenName: str = "",
    fatherNationality: str = "",
    fatherBirthDate: str = "",
    motherFamilyName: str = "",
    motherGivenName: str = "",
    motherNationality: str = "",
    motherBirthDate: str = "",
    passportFamilyName: str = "",
    old_notApplyItems=[],
    old_streetAddr: str = "",
    old_phoneNumber: str = "",
    old_mobilePhoneNumber: str = "",
    old_parents=[],
    old_children=[],
    old_relatives=[],
    old_haveSpouseFlag=False,
    old_spouses=[],
    inviterFamilyName: str = "",
    inviterGivenName: str = "",
    inviterRelation: str = "",
    employer_phone: str = "",
) -> FamilyInfoProfile:

    not_apply_items = []
    spouses_info = []
    parents_info = []
    parent_female_family, parent_female_first = _emergency_female_contact_names()
    phone = mobile_utils.generate_supervisor_tel(FAMILY_DEFAULT_PHONE)
    if haveSpouseFlag is not True:
        not_apply_items.append(
            {
                "notApplyCode": "spouse",
                "remark": "",
            }
        )
        spouses_info = [_empty_spouse_entry()]
    else:
        spouses_info = [
            _infor_spouse_entry(
                spouseFamilyName,
                spouseFirstName,
                spouseNationalityCountry,
                spouseBirthday,
                spouseBirthCountry,
                spouseBirthCity,
                spouseBirthCounty,
                spouseAddress,
            )
        ]

    children_payload = [item for item in (children or []) if isinstance(item, dict)]
    effective_have_child_flag = haveChildFlag or bool(children_payload)
    if children_payload:
        child_info = [
            _child_entry(
                str(
                    item.get("childFamilyName", item.get("familyName", "")) or ""
                ).upper(),
                str(
                    item.get("childGivenName", item.get("firstName", "")) or ""
                ).upper(),
                str(
                    item.get("childNationality", item.get("nationalityCountry", ""))
                    or family_nationality
                ).upper(),
                str(item.get("childBirthDate", item.get("birthday", "")) or ""),
            )
            for item in children_payload
        ]
    elif effective_have_child_flag is not True:
        not_apply_items.append(
            {
                "notApplyCode": "children",
                "remark": "",
            }
        )
        child_info = []
    else:
        print("have child")
        if childNationality == "":
            childNationality = family_nationality
        child_info = [
            _child_entry(
                childFamilyName, childGivenName, childNationality, childBirthDate
            )
        ]
        print(child_info)

    if fatherFamilyName == "" and fatherGivenName == "":
        if (not is_under_18) and is_over_50:
            not_apply_items.append(
                {
                    "notApplyCode": "father",
                    "remark": FAMILY_FATHER_NOT_APPLY_REMARK,
                },
            )
        else:
            parents_info.append(
                {
                    "sort": "1",
                    "relation": FAMILY_PARENT_RELATION_FATHER,
                    "familyName": passportFamilyName,
                    "firstName": random.choice(GIVEN_MALE_VIETNAMESE_NAMES).upper(),
                    "nationalityCountry": family_nationality.upper(),
                    "profession": "",
                    "otherSpecify": "",
                    "birthday": _parent_birthday(main_account_birth_date),
                    "inChinaFlag": False,
                    "statusInChina": "",
                    "statusInChinaDetail": "",
                    "tt1": False,
                    "tt2": "",
                    "profession": "",
                    "address": "",
                    "dd2": "",
                    "dd3": "",
                    "country": "",
                    "province": "",
                    "city": "",
                    "county": "",
                }
            )
    else:
        parents_info.append(
            {
                "sort": "1",
                "relation": FAMILY_PARENT_RELATION_FATHER,
                "familyName": fatherFamilyName,
                "firstName": fatherGivenName,
                "nationalityCountry": family_nationality.upper(),
                "profession": "",
                "otherSpecify": "",
                "birthday": fatherBirthDate,
                "inChinaFlag": False,
                "statusInChina": "",
                "statusInChinaDetail": "",
                "tt1": False,
                "tt2": "",
                "profession": "",
                "address": "",
                "dd2": "",
                "dd3": "",
                "country": "",
                "province": "",
                "city": "",
                "county": "",
            }
        )
    if motherFamilyName == "" and motherGivenName == "":
        parents_info.append(
            {
                "sort": "1",
                "relation": FAMILY_PARENT_RELATION_MOTHER,
                "familyName": parent_female_family,
                "firstName": parent_female_first,
                "nationalityCountry": family_nationality.upper(),
                "profession": "",
                "otherSpecify": "",
                "birthday": _parent_birthday(main_account_birth_date),
                "inChinaFlag": False,
                "statusInChina": "",
                "statusInChinaDetail": "",
            }
        )

    else:
        parents_info.append(
            {
                "sort": "1",
                "relation": FAMILY_PARENT_RELATION_MOTHER,
                "familyName": motherFamilyName,
                "firstName": motherGivenName,
                "nationalityCountry": family_nationality.upper(),
                "profession": "",
                "otherSpecify": "",
                "birthday": motherBirthDate,
                "inChinaFlag": False,
                "statusInChina": "",
                "statusInChinaDetail": "",
            }
        )

    parents_src = []
    if old_parents != []:
        parents_src = old_parents if old_parents != [] else parents_info
    else:
        parents_src = parents_info

    has_inviter = any(
        (
            str(inviterFamilyName or "").strip(),
            str(inviterGivenName or "").strip(),
            str(inviterRelation or "").strip(),
        )
    )
    relative_src = (
        [_relative_entry(inviterFamilyName, inviterGivenName, inviterRelation)]
        if has_inviter
        else old_relatives
    )
    # South: no relatives in China, even with an inviter or an old application.
    if REGION == REGION_SOUTH:
        relative_src = []

    notApplyItems_src = []
    if old_notApplyItems != []:
        notApplyItems_src = (
            old_notApplyItems if old_notApplyItems != [] else not_apply_items
        )
    else:
        notApplyItems_src = not_apply_items

    children_src = child_info if child_info else old_children

    spouses_src = []
    if old_spouses != []:
        spouses_src = old_spouses if old_spouses != [] else spouses_info
    else:
        spouses_src = spouses_info
    spouses_src = [_order_spouse_fields(spouse) for spouse in (spouses_src or [])]

    street_addr = (
        old_streetAddr
        if old_streetAddr != ""
        else (
            f"{random.choice(VIETNAM_ADMIN[province_city_code])}, {province_city_code}"
            if VIETNAM_ADMIN.get(province_city_code)
            else province_city_code
        )
    )
    spouses_src = [
        _with_spouse_defaults(spouse, street_addr, spouseAddress) for spouse in spouses_src
    ]

    family_json: dict[str, Any] = {
        "applyCountry": "",
        "finishedStep": 9,
        "embassy": DEFAULT_EMBASSY,
        "tempSaveFlag": False,
        "userId": "",
        "country": "",
        "province": "",
        "city": "",
        "county": "",
        "zipCode": "",
        # Priority: old application > employer_phone from /run > generated.
        "mobilePhoneNumber": old_mobilePhoneNumber or employer_phone or phone,
        "phoneNumber": old_phoneNumber or employer_phone or phone,
        "email": "",
        "streetAddr": street_addr,
        "notApplyItems": [_to_dict(i) for i in (notApplyItems_src or [])],
        "haveSpouseFlag": (
            old_haveSpouseFlag
            if old_haveSpouseFlag
            else ("" if haveSpouseFlag is not True else haveSpouseFlag)
        ),
        "haveChildFlag": (
            "" if effective_have_child_flag is not True else effective_have_child_flag
        ),
        "spouses": [_to_dict(i) for i in (spouses_src or [])],
        "children": [_with_child_profession(_to_dict(i)) for i in (children_src or [])],
        "relatives": [_to_dict(i) for i in (relative_src or [])],
        "relativeRelativeFlag": bool(relative_src),
        "applyid": applyid,
        "parents": [_to_dict(i) for i in (parents_src or [])],
        "lang": DEFAULT_LANG,
    }
    return FamilyInfoProfile.from_dict(family_json)


def _emergency_contact_names() -> tuple[str, str]:
    parts = random.choice(VIETNAMESE_NAMES).upper().split()
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def _emergency_male_contact_names() -> tuple[str, str]:
    parts = random.choice(MALE_VIETNAMESE_NAMES).upper().split()
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def _emergency_female_contact_names() -> tuple[str, str]:
    parts = random.choice(FEMALE_VIETNAMESE_NAMES).upper().split()
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


@dataclass
class TravelInputs:
    """Everything a visa profile may need to build the SaveTravelInfo body."""

    applyid: str
    emergency_family: str
    emergency_first: str
    emergency_phone_number: str
    emergency_relation: str
    is_under_18: bool
    has_additional_names: bool
    haveChildFlag: bool
    hotel_type: int
    arrival_date: date
    leave_date: date
    arrivalVehicleType: str
    leaveVehicleType: str
    is_private: bool
    inviteCompanyName: str = ""
    company_address: str = ""
    inviteSchoolName: str = ""
    school_address: str = ""
    apply_visa_validity: Any | None = None
    inviterFamilyName: str = ""
    inviterGivenName: str = ""
    inviterIdCard: str = ""
    inviterRelation: str = ""
    inviterAddress: str = ""
    inviterPhone: str = ""
    inviteCompanyPhone: str = ""
    inviteZipCode: str = ""
    inviterProvincePinyin: str = ""
    inviterCityPinyin: str = ""
    inviterDistrictPinyin: str = ""
    visa_duration: str = ""
    companyNameVi: str = ""
    companyAddressUpperNoAccent: str = ""

    @property
    def arrival_str(self) -> str:
        return date_util.iso_date_str(self.arrival_date)

    @property
    def leave_str(self) -> str:
        return date_util.iso_date_str(self.leave_date)

    def emergency(self) -> dict[str, str]:
        return {
            "applyid": self.applyid,
            "emergency_family": self.emergency_family,
            "emergency_first": self.emergency_first,
            "emergency_phone_number": self.emergency_phone_number,
            "emergency_relation": self.emergency_relation,
        }


def getTravelCommonInfo(
    *,
    applyid: str,
    emergency_family: str,
    emergency_first: str,
    emergency_phone_number: str,
    emergency_relation: str,
) -> Dict[str, Any]:
    """
    Build the common (#same) part of travel_json.
    """
    return {
        "finishedStep": 9,
        "embassy": DEFAULT_EMBASSY,
        "tempSaveFlag": False,
        "userId": "",
        "disposableFunds": "",
        "disposableFundsCurrency": "",
        "sponsorCity": "",
        "sponsorCountry": "",
        "sponsorCounty": "",
        "sponsorEmail": "",
        "sponsorName": "",
        "sponsorPhoneNumber": "",
        "sponsorProvince": "",
        "sponsorRelation": "",
        "sponsorType": "",
        "sponsorZipCode": "",
        "emergencyCity": "",
        "emergencyContactFamilyName": emergency_family,
        "emergencyContactFirstName": emergency_first,
        "emergencyContactMiddlename": "",
        "emergencyCountry": "",
        "emergencyCounty": "",
        "emergencyEmail": "",
        "emergencyPhoneNumber": (
            emergency_phone_number
            if emergency_phone_number
            else mobile_utils.generate_supervisor_tel("0964585356")
        ),
        "emergencyProvince": "",
        "emergencyRelation": (
            TRAVEL_EMERGENCY_RELATION
            if emergency_relation == ""
            else emergency_relation
        ),
        "emergencyStreetAddr": "",
        "emergencyZipCode": "",
        "payForTravel": TRAVEL_PAY_FOR_SELF,
        "payForTravelName": "",
        "payForTravelPhoneNumber": "",
        "payForTravelEmail": "",
        "payForTravelOrganizationName": "",
        "payForTravelRelation": "",
        "payForTravelAddr": "",
        "payForTravelCountry": "",
        "havePeersFlag": False,
        "applyid": applyid,
        "lang": DEFAULT_LANG,
    }


def getL15TravelInfo(
    *,
    applyid: str,
    emergency_family: str,
    emergency_first: str,
    emergency_phone_number: str,
    emergency_relation: str,
    is_under_18: bool,
    has_additional_names: bool,
    haveChildFlag: bool,
    hotel_type: str,
    arrival_str: str,
    leave_str: str,
    arrivalVehicleType: str,
    leaveVehicleType: str,
    is_private: bool,
    hotels: list[dict[str, Any]] | None = None,
    additions_keep_hotel: bool = False,
) -> Dict[str, Any]:
    """
    Full travel_json = #same + specific (hotel/flight/date) part.

    ``additions_keep_hotel`` (South L30): with additional names keep the
    chosen hotel instead of Nanxing, matching the generated hotel file.
    """
    travel_json: Dict[str, Any] = getTravelCommonInfo(
        applyid=applyid,
        emergency_family=emergency_family,
        emergency_first=emergency_first,
        emergency_phone_number=emergency_phone_number,
        emergency_relation=emergency_relation,
    )
    item_travel = (hotels or L_15_HOTEL_INFO)[hotel_type]
    keep_hotel = has_additional_names and additions_keep_hotel
    if not keep_hotel and (is_under_18 or has_additional_names):
        item_travel = UNDER_18_HOTEL_INFO[0]
    addr = (item_travel.get("address") or "").strip()
    addr_100 = ""
    if len(addr) > 100:
        cut = addr[:100]
        # nếu ký tự thứ 100 đang nằm giữa 1 từ thì lùi về khoảng trắng gần nhất
        last_space = cut.rfind(" ")
        addr_100 = cut[:last_space].rstrip() if last_space != -1 else cut.rstrip()
    else:
        addr_100 = addr
    travel_json.update(
        {
            "invitationNumber": "",
            "inviteCity": item_travel.get("citySelectedBox"),
            "inviteCounty": "",
            "inviteEmail": "",
            "inviteName": item_travel.get("name"),
            "invitePhoneNumber": mobile_utils.generate_supervisor_tel("15920187600"),
            "inviteProvince": item_travel.get("inviteProvince"),
            "inviteRelation": item_travel.get("relationship"),
            "inviteZipCode": "",
            "travelCompanion": [],
            "notApplyItems": [],
            "arrivalVehicleType": arrivalVehicleType,
            "arrivalCity": item_travel.get("citySelectedBox"),
            "arrivalCounty": item_travel.get("arrivalCounty"),
            "stayCity": "",
            "stayCounty": "",
            "travelAddr": "",
            "stayInfo": [
                {
                    "sort": 1,
                    "stayCity": item_travel.get("citySelectedBox"),
                    "stayCounty": item_travel.get("arrivalCounty"),
                    "travelAddr": addr_100,
                    "arrivalDate": arrival_str,
                    "leaveDate": leave_str,
                }
            ],
            "leaveCity": item_travel.get("citySelectedBox"),
            "leaveCounty": "",
            "leaveDate": leave_str,
            "leaveVehicleType": leaveVehicleType,
            "arrivalDate": arrival_str,
        }
    )

    return travel_json


def getL30TravelInfo(
    *,
    applyid: str,
    emergency_family: str,
    emergency_first: str,
    emergency_phone_number: str,
    emergency_relation: str,
    is_under_18: bool,
    haveChildFlag: bool,
    arrival_date: date,
    arrivalVehicleType: str,
    leaveVehicleType: str,
    is_private: bool,
) -> Dict[str, Any]:
    """
    Full travel_json = #same + specific (hotel/flight/date) part.
    """
    travel_json: Dict[str, Any] = getTravelCommonInfo(
        applyid=applyid,
        emergency_family=emergency_family,
        emergency_first=emergency_first,
        emergency_phone_number=emergency_phone_number,
        emergency_relation=emergency_relation,
    )

    # arrival_str = date_util.build_three_stays(arrival_date)
    stays = date_util.build_three_stays(arrival_date)

    stayInfo = []
    for i, hotel in enumerate(L_30_HOTEL_INFO):
        addr = (L_30_HOTEL_INFO[i].get("address") or "").strip()
        addr_100 = ""
        if len(addr) > 100:
            cut = addr[:100]
            # nếu ký tự thứ 100 đang nằm giữa 1 từ thì lùi về khoảng trắng gần nhất
            last_space = cut.rfind(" ")
            addr_100 = cut[:last_space].rstrip() if last_space != -1 else cut.rstrip()
        else:
            addr_100 = addr
        stayInfo.append(
            {
                "sort": i + 1,
                "stayCity": hotel.get("citySelectedBox"),
                "stayCounty": hotel.get("arrivalCounty"),
                "travelAddr": hotel.get("travelAddr") or hotel.get("addr") or addr_100,
                "arrivalDate": stays[i]["arrivalDate"],
                "leaveDate": stays[i]["leaveDate"],
            }
        )

    travel_json.update(
        {
            "invitationNumber": "",
            "inviteCity": L_30_HOTEL_INFO[0].get("citySelectedBox"),
            "inviteCounty": L_30_HOTEL_INFO[0].get("arrivalCounty"),
            "inviteEmail": "",
            "inviteName": L_30_HOTEL_INFO[0].get("name"),
            "invitePhoneNumber": mobile_utils.generate_supervisor_tel("15920187600"),
            "inviteProvince": L_30_HOTEL_INFO[0].get("inviteProvince"),
            "inviteRelation": L_30_HOTEL_INFO[0].get("relationship"),
            "inviteZipCode": "",
            "travelCompanion": [],
            "notApplyItems": [],
            "arrivalVehicleType": arrivalVehicleType,
            "arrivalCity": L_30_HOTEL_INFO[0].get("citySelectedBox"),
            "arrivalCounty": L_30_HOTEL_INFO[0].get("arrivalCounty"),
            "stayCity": "",
            "stayCounty": "",
            "travelAddr": "",
            "stayInfo": stayInfo,
            "leaveCity": L_30_HOTEL_INFO[-1].get("citySelectedBox"),
            "leaveCounty": L_30_HOTEL_INFO[-1].get("arrivalCounty"),
            "leaveDate": stays[-1]["leaveDate"],
            "leaveVehicleType": leaveVehicleType,
            "arrivalDate": stays[0]["arrivalDate"],
        }
    )

    return travel_json


def build_travel_info_profile(
    profile,
    applyid: str,
    payName: str,
    payMobile: str,
    is_under_18: bool,
    haveChildFlag: bool,
    fatherFamilyName: str,
    fatherGivenName: str,
    motherFamilyName: str,
    motherGivenName: str,
    arrival_date: date,
    leave_date: date,
    hotel_type: int,
    has_additional_names: bool,
    arrivalVehicleType: str,
    leaveVehicleType: str,
    is_private: bool,
    inviteCompanyName: str = "",
    company_address: str = "",
    inviteSchoolName: str = "",
    school_address: str = "",
    companyPhone: str = "",
    managerName: str = "",
    apply_visa_validity: Any | None = None,
    inviterFamilyName: str = "",
    inviterGivenName: str = "",
    inviterIdCard: str = "",
    inviterRelation: str = "",
    inviterAddress: str = "",
    inviterPhone: str = "",
    inviteCompanyPhone: str = "",
    inviteZipCode: str = "",
    inviterProvincePinyin: str = "",
    inviterCityPinyin: str = "",
    inviterDistrictPinyin: str = "",
    visa_duration: str = "",
    companyNameVi: str = "",
    companyAddressUpperNoAccent: str = "",
    emergencyFamilyName: str = "",
    emergencyGivenName: str = "",
    emergencyRelationship: str = "",
    emergencyPhone: str = "",
) -> TravelInfoProfile:
    print(f"is_under_18: {is_under_18}, haveChildFlag: {haveChildFlag}")
    emergency_relation = TRAVEL_EMERGENCY_RELATION
    emergency_phone_number = ""
    emergency_family, emergency_first = _emergency_contact_names()
    if fatherFamilyName != "" and fatherGivenName != "":
        emergency_family = fatherFamilyName
        emergency_first = fatherGivenName
        emergency_relation = EMERGENCY_RELATION_FATHER
    if motherFamilyName != "" and motherGivenName != "":
        emergency_family = motherFamilyName
        emergency_first = motherGivenName
        emergency_relation = EMERGENCY_RELATION_MOTHER
    if (
        profile.manager_is_emergency_contact
        and companyPhone.strip()
        and managerName.strip()
    ):
        normalized_name = _normalize_ascii_upper(managerName)
        name_parts = normalized_name.split()
        if name_parts:
            emergency_family = name_parts[0]
            emergency_first = " ".join(name_parts[1:])

        emergency_relation = TRAVEL_EMERGENCY_RELATION_MANAGER
        emergency_phone_number = companyPhone.strip()

    # Emergency contact: /run payload, else the fixed one from env, else the
    # defaults above (parents / manager / random name).
    emergency_email = ""
    payload_has_emergency = any(
        str(v or "").strip()
        for v in (emergencyFamilyName, emergencyGivenName, emergencyPhone)
    )
    if not payload_has_emergency and EMERGENCY_CONTACT_NAME:
        env_name = _normalize_ascii_upper(EMERGENCY_CONTACT_NAME.replace("đ", "d").replace("Đ", "D")).split()
        emergency_family = env_name[0]
        emergency_first = " ".join(env_name[1:])
        emergency_relation = EMERGENCY_CONTACT_RELATION or emergency_relation
        emergency_phone_number = EMERGENCY_CONTACT_PHONE or emergency_phone_number
        emergency_email = EMERGENCY_CONTACT_EMAIL
    # Explicit emergency contact data from /run has the highest priority.
    if str(emergencyFamilyName or "").strip():
        emergency_family = str(emergencyFamilyName).strip()
    if str(emergencyGivenName or "").strip():
        emergency_first = str(emergencyGivenName).strip()
    if str(emergencyRelationship or "").strip():
        emergency_relation = str(emergencyRelationship).strip()
    if str(emergencyPhone or "").strip():
        emergency_phone_number = str(emergencyPhone).strip()
    travel = TravelInputs(
        applyid=applyid,
        emergency_family=emergency_family,
        emergency_first=emergency_first,
        emergency_phone_number=emergency_phone_number,
        emergency_relation=emergency_relation,
        is_under_18=is_under_18,
        has_additional_names=has_additional_names,
        haveChildFlag=haveChildFlag,
        hotel_type=hotel_type,
        arrival_date=arrival_date,
        leave_date=leave_date,
        arrivalVehicleType=arrivalVehicleType,
        leaveVehicleType=leaveVehicleType,
        is_private=is_private,
        inviteCompanyName=inviteCompanyName,
        company_address=company_address,
        inviteSchoolName=inviteSchoolName,
        school_address=school_address,
        apply_visa_validity=apply_visa_validity,
        inviterFamilyName=inviterFamilyName,
        inviterGivenName=inviterGivenName,
        inviterIdCard=inviterIdCard,
        inviterRelation=inviterRelation,
        inviterAddress=inviterAddress,
        inviterPhone=inviterPhone,
        inviteCompanyPhone=inviteCompanyPhone,
        inviteZipCode=inviteZipCode,
        inviterProvincePinyin=inviterProvincePinyin,
        inviterCityPinyin=inviterCityPinyin,
        inviterDistrictPinyin=inviterDistrictPinyin,
        visa_duration=visa_duration,
        companyNameVi=companyNameVi,
        companyAddressUpperNoAccent=companyAddressUpperNoAccent,
    )
    travel_json = profile.build_travel_json(travel)

    has_payer = payMobile != "" and payName != ""
    # Q1 / Q2 / S2 (always_self_paid): "self", except a child under 18 whose
    # payer (parent, read by WF-04E) is in the curl - both regions.
    if profile.always_self_paid and not (is_under_18 and has_payer):
        travel_json.setdefault("payForTravel", TRAVEL_PAY_FOR_SELF)
    elif has_payer:
        travel_json.update(
            {
                "payForTravel": TRAVEL_PAY_FOR_OTHER,
                "payForTravelName": payName,
                "payForTravelPhoneNumber": payMobile,
                "payForTravelEmail": "",
            }
        )
    profile.finalize_travel_json(travel_json, travel)
    if REGION == REGION_SOUTH:
        travel_json["inviteCounty"] = travel_json.get("arrivalCounty") or ""
        travel_json["emergencyEmail"] = contact_email(
            travel_json.get("emergencyPhoneNumber", ""),
            travel_json.get("emergencyContactFamilyName", ""),
            travel_json.get("emergencyContactFirstName", ""),
        )
    # M / Q1 / Q2, both regions: the inviter's email comes from their phone.
    if profile.code in ("M", "Q1", "Q2"):
        email = invite_email(travel_json.get("invitePhoneNumber", ""))
        if email:
            travel_json["inviteEmail"] = email
    if emergency_email:
        travel_json["emergencyEmail"] = emergency_email
    return TravelInfoProfile.from_dict(travel_json)


def china_mobile(phone: Any) -> str:
    """'13799464249' / '+86 137-9946-4249' -> '13799464249'; '' when the number
    is not a Chinese mobile (11 digits starting with 1, optional 86 prefix)."""
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if len(digits) == 13 and digits.startswith("86"):
        digits = digits[2:]
    return digits if len(digits) == 11 and digits.startswith("1") else ""


def invite_email(phone: Any) -> str:
    """Inviter's email: "<phone digits>@qq.cn" (COVA allows 50 characters).
    A Chinese mobile drops its 86 prefix; with several numbers ("a / b"),
    only the first is used. "" when there is no digit."""
    first = re.split(r"[/,;]", str(phone or ""), maxsplit=1)[0]
    digits = china_mobile(first) or "".join(ch for ch in first if ch.isdigit())
    return f"{digits[:40]}@qq.cn" if digits else ""


def contact_email(phone: Any, *name_parts: str) -> str:
    """Email for a person (both regions), chosen by their phone number:
    Chinese mobile -> "<phone>@qq.cn";
    otherwise (Vietnamese) -> "<name>_<3 random digits>@gmail.com".
    "" when there is neither a Chinese phone nor a latin name."""
    cn_phone = china_mobile(phone)
    if cn_phone:
        return f"{cn_phone}@qq.cn"
    gmail = name_to_gmail(*name_parts)
    suffix = f"{random.randrange(1000):03d}"
    return gmail.replace("@gmail.com", f"_{suffix}@gmail.com") if gmail else ""


def name_to_gmail(*name_parts: str) -> str:
    """ "Nguyễn Văn" + "Đức" -> "nguyenvanduc@gmail.com"; "" when there is no name."""
    text = (
        " ".join(str(part or "") for part in name_parts)
        .replace("đ", "d")
        .replace("Đ", "D")
    )
    text = unicodedata.normalize("NFD", text)
    local = "".join(
        ch
        for ch in text
        if unicodedata.category(ch) != "Mn" and ch.isascii() and ch.isalnum()
    ).lower()
    return f"{local}@gmail.com" if local else ""


def _previous_travel_base(applyid: str) -> dict[str, Any]:
    return {
        "applyCountry": "",
        "finishedStep": 9,
        "embassy": DEFAULT_EMBASSY,
        "tempSaveFlag": False,
        "userId": "",
        "applyid": applyid,
        "lang": DEFAULT_LANG,
        "notApplyItems": [],
    }


def _build_no_previous_china_travel_body(applyid: str) -> dict[str, Any]:
    """First-time / no prior China travel: all flags False, lists empty."""
    return {
        **_previous_travel_base(applyid),
        "arrivedChinaFlag": False,
        "chinaResidenceLicenseFlag": False,
        "collectFingerprintCountry": "",
        "collectFingerprintDate": "",
        "collectFingerprintFlag": False,
        "collectFingerprintPlace": "",
        "haveChinaVisaFlag": False,
        "haveOtherVisaFlag": False,
        "issueDate": "",
        "issuePlace": "",
        "visitedOtherCountryFlag": False,
        "lostChinaVisaDate": "",
        "lostChinaVisaFlag": False,
        "lostChinaVisaNumber": "",
        "lostChinaVisaPlace": "",
        "otherCountries": "",
        "otherVisas": "",
        "previousTravelInChinaInfos": [],
        "provideChinaVisaDetailFlag": False,
        "residenceLicenseNumber": "",
        "visaNumber": "",
        "visaType": "",
        "firstApplyChinaVisaFlag": False,
    }


def build_previous_china_travel_body(
    applyid: str,
    haveChinaVisaFlag: bool = False,
    old_visaType: str = "",
    old_visaNumber: str = "",
    old_issueDate: str = "",
    old_issuePlace: str = "",
    haveOtherVisaFlag: str = "",
    old_otherVisas: str = "",
    old_otherCountries: str = "",
    collectFingerprintFlag: bool = False,
    chinaResidenceLicenseFlag: bool = False,
    residenceLicenseNumber: str = "",
) -> dict[str, Any]:
    """Applicant has been to China before: fill prior-visit and visa fields.
    A Chinese residence permit next to the old visa only adds its number."""

    errs = validate_payload(
        {
            "arrivedChinaFlag": True,
            "haveChinaVisaFlag": haveChinaVisaFlag,
            "visaType": old_visaType,
            "visaNumber": old_visaNumber,
            "issueDate": old_issueDate,
            "issuePlace": old_issuePlace,
            "haveOtherVisaFlag": haveOtherVisaFlag,
            "otherVisas": list_to_csv_country_codes(old_otherVisas),
            "otherCountries": list_to_csv_country_codes(old_otherCountries),
        }
    )

    if errs:
        print("INVALID:")
        log_event(
            {
                "step": "Step 8: SavePreviousTravelInfo",
                "status": f"Validate step previous travel error '{errs}'",
            }
        )
        for e in errs:
            print("-", e)
    return {
        **_previous_travel_base(applyid),
        "arrivedChinaFlag": True,
        "chinaResidenceLicenseFlag": chinaResidenceLicenseFlag,
        "collectFingerprintCountry": "",
        "collectFingerprintDate": "",
        "collectFingerprintFlag": collectFingerprintFlag,
        "collectFingerprintPlace": "",
        "lostChinaVisaDate": "",
        "lostChinaVisaFlag": False,
        "lostChinaVisaNumber": "",
        "lostChinaVisaPlace": "",
        "otherCountries": "",
        "provideChinaVisaDetailFlag": False,
        "residenceLicenseNumber": residenceLicenseNumber,
        "previousTravelInChinaInfos": [
            {
                "sort": 1,
                "arrivalDate": "",
                "leaveDate": "",
                "arrivalCity": "",
                "arrivalCounty": "",
                "travelAddr": "",
            }
        ],
        "visaNumber": old_visaNumber,
        "visaType": old_visaType,
        "firstApplyChinaVisaFlag": not haveChinaVisaFlag,
        "otherVisas": old_otherVisas,
        "haveChinaVisaFlag": haveChinaVisaFlag,
        "haveOtherVisaFlag": haveOtherVisaFlag,
        "issueDate": old_issueDate,
        "issuePlace": old_issuePlace,
        "visitedOtherCountryFlag": not _is_blank(old_otherCountries),
    }


def build_previous_travel_info_profile(
    applyid: str,
    arrivedChinaFlag: bool = False,
    haveChinaVisaFlag: bool = False,
    old_visaType: str = "",
    old_visaNumber: str = "",
    old_issueDate: str = "",
    old_issuePlace: str = "",
    haveOtherVisaFlag: str = "",
    old_otherVisas: str = "",
    old_otherCountries: str = "",
    collectFingerprintFlag: bool = False,
    chinaResidenceLicenseFlag: bool = False,
    residenceLicenseNumber: str = "",
    residence_issueDate: str = "",
    residence_issuePlace: str = "",
) -> PreviousTravelInfoProfile:
    residenceLicenseNumber = str(residenceLicenseNumber or "").strip()
    has_residence_permit = bool(chinaResidenceLicenseFlag and residenceLicenseNumber)

    if has_residence_permit and not haveChinaVisaFlag:
        previous_travel_json = _build_residence_permit_only_body(
            applyid,
            residenceLicenseNumber,
            residence_issueDate,
            residence_issuePlace,
            haveOtherVisaFlag,
            old_otherVisas,
            old_otherCountries,
            collectFingerprintFlag,
        )
    elif not arrivedChinaFlag:
        previous_travel_json = _build_no_previous_china_travel_body(applyid)
    else:
        previous_travel_json = build_previous_china_travel_body(
            applyid,
            haveChinaVisaFlag,
            old_visaType,
            old_visaNumber,
            old_issueDate,
            old_issuePlace,
            haveOtherVisaFlag,
            old_otherVisas,
            old_otherCountries,
            collectFingerprintFlag,
            chinaResidenceLicenseFlag,
            residenceLicenseNumber if has_residence_permit else "",
        )
    return PreviousTravelInfoProfile.from_dict(previous_travel_json)


def _build_residence_permit_only_body(
    applyid: str,
    residenceLicenseNumber: str,
    residence_issueDate: str = "",
    residence_issuePlace: str = "",
    haveOtherVisaFlag: bool = False,
    old_otherVisas: Any = "",
    old_otherCountries: Any = "",
    collectFingerprintFlag: bool = False,
) -> dict[str, Any]:
    """Chinese residence permit and no old Chinese visa (both regions): the permit
    stands in for the visa (visaType "Other", visaNumber = permit number), as
    the COVA form sends it (arrivedChinaFlag stays False)."""
    issue_date = str(residence_issueDate or "").strip()
    issue_place = str(residence_issuePlace or "").strip().upper()
    body = {
        **_previous_travel_base(applyid),
        "arrivedChinaFlag": False,
        "chinaResidenceLicenseFlag": True,
        "collectFingerprintCountry": "",
        "collectFingerprintDate": "",
        "collectFingerprintFlag": collectFingerprintFlag,
        "collectFingerprintPlace": "",
        "haveChinaVisaFlag": True,
        "haveOtherVisaFlag": haveOtherVisaFlag,
        "issueDate": issue_date,
        "issuePlace": issue_place,
        "visitedOtherCountryFlag": not _is_blank(old_otherCountries),
        "lostChinaVisaDate": "",
        "lostChinaVisaFlag": "",
        "lostChinaVisaNumber": "",
        "lostChinaVisaPlace": "",
        "otherCountries": "",
        "otherVisas": old_otherVisas,
        "previousTravelInChinaInfos": [],
        "provideChinaVisaDetailFlag": "",
        "residenceLicenseNumber": residenceLicenseNumber,
        "visaNumber": residenceLicenseNumber,
        "visaType": CHINA_RESIDENCE_PERMIT_VISA_TYPE,
        "firstApplyChinaVisaFlag": False,
    }
    errs = validate_payload(
        {
            **body,
            "otherVisas": list_to_csv_country_codes(old_otherVisas),
            "otherCountries": list_to_csv_country_codes(old_otherCountries),
        }
    )
    if not issue_date or not issue_place:
        errs.append("Giấy cư trú TQ thiếu issueDate hoặc issuePlace.")
    if errs:
        log_event(
            {
                "step": "Step 8: SavePreviousTravelInfo",
                "status": f"Validate step previous travel error '{errs}'",
            }
        )
    return body


def _is_blank(x: Any) -> bool:
    if x is None:
        return True
    if isinstance(x, str):
        return x.strip() == ""
    if isinstance(x, (list, tuple, set)):
        return len([i for i in x if not _is_blank(i)]) == 0
    return False


def _clean_list(xs):
    if xs is None:
        return []
    if isinstance(xs, str):
        xs = [xs]
    return [str(x).strip().upper() for x in xs if not _is_blank(x)]


def validate_payload(p: dict) -> list[str]:
    """
    Check theo logic boolean flags:
    - haveChinaVisaFlag=True => visaType REQUIRED and must be valid
    - haveOtherVisaFlag=True => otherVisas MUST have >=1 country code
    - otherCountries: optional, nhưng nếu có thì không được chứa rỗng
    Trả về list lỗi (rỗng => hợp lệ)
    """
    errors = []

    arrivedChinaFlag = bool(p.get("arrivedChinaFlag", False))
    haveChinaVisaFlag = bool(p.get("haveChinaVisaFlag", False))
    haveOtherVisaFlag = bool(p.get("haveOtherVisaFlag", False))

    visaType = p.get("visaType")
    otherVisas = _clean_list(p.get("otherVisas"))

    if haveChinaVisaFlag:
        if _is_blank(visaType):
            errors.append("haveChinaVisaFlag=True nhưng thiếu visaType (required).")
        else:
            vt = str(visaType).strip().upper()
            if vt not in ALLOWED_CHINA_VISA_TYPES:
                errors.append(
                    f"visaType='{visaType}' không hợp lệ (không nằm trong whitelist)."
                )

    if haveOtherVisaFlag:
        if len(otherVisas) == 0:
            errors.append(
                "haveOtherVisaFlag=True nhưng otherVisas rỗng (cần ít nhất 1 mã quốc gia)."
            )

    raw_other_countries = p.get("otherCountries")
    if isinstance(raw_other_countries, (list, tuple)) and any(
        _is_blank(x) for x in raw_other_countries
    ):
        errors.append("otherCountries có phần tử rỗng, cần loại bỏ hoặc không gửi.")

    # Residence permit only: COVA sends arrivedChinaFlag=False with
    # haveChinaVisaFlag=True and visaType "Other".
    residence_permit_only = bool(p.get("chinaResidenceLicenseFlag")) and (
        str(visaType or "").strip() == CHINA_RESIDENCE_PERMIT_VISA_TYPE
    )
    if (not arrivedChinaFlag) and haveChinaVisaFlag and not residence_permit_only:
        errors.append(
            "arrivedChinaFlag=False nhưng haveChinaVisaFlag=True (kiểm tra lại logic)."
        )

    return errors


def list_to_csv_country_codes(xs, *, upper=True):
    if xs is None:
        return ""
    if isinstance(xs, str):
        return xs.strip().upper() if upper else xs.strip()

    cleaned = []
    for x in xs:
        if x is None:
            continue
        s = str(x).strip()
        if not s:
            continue
        cleaned.append(s.upper() if upper else s)

    return ",".join(cleaned)


def build_upload_material_body(
    file_path: str, categoryCode: str, materialCode: str, businessId: str
) -> UploadMaterialBody:
    return UploadMaterialBody(
        filePath=str(file_path),
        fileName=os.path.basename(str(file_path)),
        categoryCode=categoryCode,
        materialCode=materialCode,
        businessId=businessId,
    )


def build_other_info(
    applyid: str,
) -> OtherInformationProfile:
    other_info_items = [
        OtherInfoItem(
            sort=str(i),
            itemValue=False,
            itemNote="",
        )
        for i in range(1, 12)
    ]

    profile = OtherInformationProfile(
        applyCountry="",
        finishedStep=9,
        embassy=DEFAULT_EMBASSY,
        tempSaveFlag=False,
        userId="",
        militaryServiceInfos=[],
        otherInfoItems=other_info_items,
        itemValue3="",
        applyid=applyid,
        notApplyItems=[],
        otherProblemFlag=False,
        lang=DEFAULT_LANG,
    )

    return profile


def build_signature_body(
    applyid: str,
) -> ContactInfoProfile:
    agent_name = os.getenv("SIGNATURE_AGENT_NAME", "GIANG SON TRAVEL").strip()
    agent_w2 = os.getenv("SIGNATURE_AGENT_W2", "752001").strip()
    agent_relationship = os.getenv("SIGNATURE_RELATIONSHIP", "KHACH HANG").strip()
    agent_addr = os.getenv("SIGNATURE_AGENT_ADDR", "HA NOI").strip()
    agent_tel = os.getenv("SIGNATURE_AGENT_TEL", "0969588832").strip()
    profile = ContactInfoProfile(
        applyCountry="",
        finishedStep=9,
        embassy=DEFAULT_EMBASSY,
        tempSaveFlag=False,
        userId="",
        agentFlag=False,
        agentName=agent_name,
        W2=agent_w2,
        relationship=agent_relationship,
        agentAddr=agent_addr,
        agentTel=agent_tel,
        applyid=applyid,
        lang="en_US",
    )

    return profile


def build_L30_guest_names(
    guest_name: list[str],
    vietnamese_name: str,
    addition_adults: list[str] | None = None,
    addition_child: list[str] | None = None,
) -> list[str]:
    names: list[str] = []

    def _append_unique(items: list[str] | None) -> None:
        for item in items or []:
            text = str(item).strip().upper()
            if text and text not in names:
                names.append(text)

    _append_unique(guest_name)
    _append_unique([vietnamese_name] if vietnamese_name else [])
    _append_unique(addition_adults)
    _append_unique(addition_child)

    while len(names) < 4:
        candidate = random.choice(VIETNAMESE_NAMES).upper()
        if candidate not in names:
            names.append(candidate)

    return names[:4]


def get_passport_code(symbol: str) -> str:
    passport_type = PASSPORT_SYMBOL_MAP.get(symbol)

    if not passport_type:
        return PASSPORT_TYPE_CODE["Ordinary"]

    return PASSPORT_TYPE_CODE.get(passport_type, PASSPORT_TYPE_CODE["Ordinary"])
