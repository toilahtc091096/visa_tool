from datetime import date

from api import (
    api_get_education_info,
    api_get_family_info,
    api_get_work_info,
    api_list_online_applications,
    api_save_education_info,
    api_save_family_info,
    api_save_work_info,
)
from constants import (
    FAMILY_PARENT_RELATION_FATHER,
    FAMILY_PARENT_RELATION_MOTHER,
    OLD_APPLY_STATUS_APPROVED,
    REGION,
    REGION_SOUTH,
)
from flows.flow_payloads import (
    build_education_info_profile,
    build_south_education_info_without_input,
    contact_email,
    build_family_info_profile,
)
from models import (
    GetEducationInfoResponse,
    GetFamilyInfoResponse,
    GetWorkInfoResponse,
    OnlineApplicationListResponse,
)
from utils import date_util, log_event
from .common import check_api_result, extract_api_error, fail_step


async def save_family_work_education(ctx, client) -> bool:
    # Always look for an approved previous application of this passport; when
    # found, its work / education / family info is reused below. A failed
    # lookup is only logged: the flow goes on as for a first application.
    ctx.step = "get_old_list"
    ctx.old_item_id = ""
    okList, metaList = await api_list_online_applications(
        client,
        ctx.token,
        ctx.tmp_secret,
        ctx.ocr_data.Response.Data.passportNumber,
        authorization=getattr(ctx, "authorization", ""),
    )
    list_error = extract_api_error(metaList.get("response"))
    log_event({"step": ctx.step, "ok": okList and list_error is None, **metaList})
    if okList and list_error is None:
        model = OnlineApplicationListResponse.from_dict(metaList["response"])
        for item in model.rows:
            if item.applyStatus == OLD_APPLY_STATUS_APPROVED:
                ctx.old_item_id = item.applyid
                break

    ctx.step = "save_work_info"
    ctx.job_type = ""
    ctx.experiences = []
    ctx.old_work_not_apply_items = []
    if ctx.old_item_id != "":
        ok, res = await api_get_work_info(
            client=client,
            token=ctx.token,
            tmp_secret=ctx.tmp_secret,
            applyid=ctx.old_item_id,
        )
        if ok:
            model = GetWorkInfoResponse.from_dict(res["response"])
            data = model.data
            if data:
                ctx.job_type = data.jobType
                ctx.experiences = data.workExperience
                ctx.old_work_not_apply_items = data.notApplyItems

    body_save_work_info = ctx.profile.build_work_info(ctx)
    ok4, meta4 = await api_save_work_info(
        client,
        ctx.token,
        ctx.tmp_secret,
        body_save_work_info,
    )
    if not await check_api_result(ctx, ok4, meta4):
        return False

    ctx.step = "save_education_info"
    ctx.educationExperience = []
    ctx.old_education_not_apply_items = []
    if ctx.old_item_id != "":
        ok, res = await api_get_education_info(
            client=client,
            token=ctx.token,
            tmp_secret=ctx.tmp_secret,
            applyid=ctx.old_item_id,
        )
        if ok:
            model = GetEducationInfoResponse.from_dict(res["response"])
            data = model.data
            if data:
                ctx.educationExperience = data.educationExperience
                ctx.old_education_not_apply_items = data.notApplyItems

    has_education_input = any(
        str(getattr(ctx, key, "") or "").strip()
        for key in ("name_of_institute", "diploma_degree", "major")
    )
    if REGION == REGION_SOUTH and not ctx.is_under_18 and not has_education_input:
        body_save_education_info = build_south_education_info_without_input(
            ctx.first_applyid,
            ctx.educationExperience,
            ctx.old_education_not_apply_items,
        )
    else:
        body_save_education_info = build_education_info_profile(
            ctx.first_applyid,
            (
                ctx.ct08_province_city_code
                if ctx.ct08_province_city_code != ""
                else ctx.province_city_code
            ),
            ctx.educationExperience,
            ctx.is_under_18,
            getattr(ctx, "name_of_institute", ""),
            getattr(ctx, "diploma_degree", ""),
            getattr(ctx, "major", ""),
            birth_date=date_util.parse_date(ctx.ocr_data.Response.Data.dateOfBirth),
        )
    ok5, meta5 = await api_save_education_info(
        client,
        ctx.token,
        ctx.tmp_secret,
        body_save_education_info,
    )
    if not await check_api_result(ctx, ok5, meta5):
        return False

    ctx.step = "save_family_info"
    ctx.old_notApplyItems = []
    ctx.old_streetAddr = ""
    ctx.old_phoneNumber = ""
    ctx.old_mobilePhoneNumber = ""
    ctx.old_parents = []
    ctx.old_children = []
    ctx.old_relatives = []
    ctx.old_haveSpouseFlag = False
    ctx.old_spouses = []
    if ctx.old_item_id != "":
        ok, res = await api_get_family_info(
            client=client,
            token=ctx.token,
            tmp_secret=ctx.tmp_secret,
            applyid=ctx.old_item_id,
        )
        if ok:
            model = GetFamilyInfoResponse.from_dict(res["response"])
            data = model.data
            if data:
                ctx.old_notApplyItems = data.notApplyItems
                ctx.old_streetAddr = data.streetAddr
                ctx.old_phoneNumber = data.phoneNumber
                ctx.old_mobilePhoneNumber = data.mobilePhoneNumber
                ctx.old_parents = data.parents
                ctx.old_children = data.children
                ctx.old_relatives = data.relatives
                ctx.old_haveSpouseFlag = data.haveSpouseFlag
                ctx.old_spouses = data.spouses

    dob = date_util.parse_date(ctx.ocr_data.Response.Data.dateOfBirth)
    if dob is None:
        return await fail_step(
            ctx,
            f"cannot parse dateOfBirth={ctx.ocr_data.Response.Data.dateOfBirth!r}",
        )
    today = date.today()
    ctx.is_over_50 = (
        today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    ) > 50

    _fill_spouse_birth_place_in_china(ctx)

    body_save_family_info = build_family_info_profile(
        ctx.first_applyid,
        (
            ctx.ct08_province_city_code
            if ctx.ct08_province_city_code != ""
            else ctx.province_city_code
        ),
        dob,
        ctx.ocr_data.Response.Data.nationality,
        ctx.haveSpouseFlag,
        ctx.is_under_18,
        ctx.is_over_50,
        ctx.spouseFamilyName,
        ctx.spouseFirstName,
        ctx.spouseNationalityCountry,
        ctx.spouseBirthday,
        ctx.spouseBirthCountry,
        ctx.spouseBirthCity,
        ctx.spouseBirthCounty,
        ctx.spouseAddress,
        ctx.haveChildFlag,
        ctx.childFamilyName,
        ctx.childGivenName,
        ctx.childNationality,
        ctx.childBirthDate,
        getattr(ctx, "children", []),
        ctx.fatherFamilyName,
        ctx.fatherGivenName,
        ctx.fatherNationality,
        ctx.fatherBirthDate,
        ctx.motherFamilyName,
        ctx.motherGivenName,
        ctx.motherNationality,
        ctx.motherBirthDate,
        ctx.ocr_data.Response.Data.passportFamilyName,
        ctx.old_notApplyItems,
        ctx.old_streetAddr,
        ctx.old_phoneNumber,
        ctx.old_mobilePhoneNumber,
        ctx.old_parents,
        ctx.old_children,
        ctx.old_relatives,
        ctx.old_haveSpouseFlag,
        ctx.old_spouses,
        ctx.inviterFamilyName,
        ctx.inviterGivenName,
        ctx.inviterRelation,
        employer_phone=str(getattr(ctx, "employer_phone", "") or "").strip(),
    )
    # Both regions: a phone from the request wins over the old application /
    # generated one.
    if getattr(ctx, "phone", ""):
        body_save_family_info.mobilePhoneNumber = ctx.phone
        body_save_family_info.phoneNumber = ctx.phone
    # Both regions: email chosen by phone (Vietnamese -> name_123@gmail.com,
    # Chinese mobile -> phone_123@qq.cn).
    # An email from the request (applicant's own, read from the INFO file) wins.
    body_save_family_info.email = getattr(ctx, "email", "") or contact_email(
        body_save_family_info.mobilePhoneNumber or body_save_family_info.phoneNumber,
        ctx.ocr_data.Response.Data.passportFamilyName or "",
        ctx.ocr_data.Response.Data.passportFirstName or "",
    )
    # Same phone / email as the form, for the S2 invitation letter.
    ctx.applicant_phone = (
        body_save_family_info.mobilePhoneNumber or body_save_family_info.phoneNumber or ""
    )
    ctx.applicant_email = body_save_family_info.email or ""
    parents = body_save_family_info.parents or []

    father = next((p for p in parents if p.relation == FAMILY_PARENT_RELATION_FATHER), None)
    mother = next((p for p in parents if p.relation == FAMILY_PARENT_RELATION_MOTHER), None)

    if not ctx.fatherFamilyName and not ctx.fatherGivenName and father:
        ctx.fatherFamilyName = father.familyName
        ctx.fatherGivenName = father.firstName

    if not ctx.motherFamilyName and not ctx.motherGivenName and mother:
        ctx.motherFamilyName = mother.familyName
        ctx.motherGivenName = mother.firstName
    ok6, meta6 = await api_save_family_info(
        client,
        ctx.token,
        ctx.tmp_secret,
        body_save_family_info,
    )
    if not await check_api_result(ctx, ok6, meta6):
        return False

    return True


def _fill_spouse_birth_place_in_china(ctx) -> None:
    """
    Spouse born in China (birthCountry CHN): birthCity / birthCounty are COVA
    codes from resources/china_locations.json, taken from the first that works:
      1. the codes sent in the curl (n8n WF-04C maps the spouse's own address),
         when birthCity is a city code in the table (birthCounty kept only if
         it is a county of that city);
      2. the spouse's Chinese address (curl `address`);
      3. the inviter's place (inviterProvincePinyin / ...), except for M,
         whose pinyin is the company's place, not the spouse's (M keeps what
         was sent).
    A level that does not resolve stays empty; outside codes are never sent.
    """
    if str(getattr(ctx, "spouseBirthCountry", "") or "").strip().upper() != "CHN":
        return
    from utils.china_location import place_from_codes, resolve_from_address

    sent = [
        str(getattr(ctx, "spouseBirthCity", "") or "").strip(),
        str(getattr(ctx, "spouseBirthCounty", "") or "").strip(),
    ]
    source = "sent"
    found = place_from_codes(*sent)
    if not found.get("city_code"):
        source = "spouse_address"
        address = str(getattr(ctx, "spouseAddress", "") or "").strip()
        found = resolve_from_address(address) if address else {}
    if found.get("city_code"):
        city, county = found["city_code"], found.get("county_code", "")
    elif str(getattr(ctx, "visa_type", "") or "").upper().startswith("M"):
        source, (city, county) = "sent_unchecked_M", sent
    else:
        from visa_types.base import china_place_from_pinyin

        source = "inviter"
        place = china_place_from_pinyin(ctx)
        city, county = place.city, place.county
    ctx.spouseBirthCity = city
    ctx.spouseBirthCounty = county
    log_event(
        {
            "step": "spouse_birth_place_in_china",
            "sent": sent,
            "source": source,
            "birthCity": ctx.spouseBirthCity,
            "birthCounty": ctx.spouseBirthCounty,
        }
    )
