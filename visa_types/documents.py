"""Documents generated for an application (hotel, flight ticket, CV...).

Each DocumentStep renders one document into ``output_folder`` of the
applicant's data folder. A profile lists the steps it needs, in order.
"""

from __future__ import annotations

import random
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any

from api import api_upload_r2_object
from constants import (
    APPLY_VISA_VALIDITY,
    CV_DATA,
    INVITER_RELATION_ZH_SOUTH,
    L_15_HOTEL_INFO,
    L_15_HOTEL_OUTPUT_PATH,
    L_15_TICKET_OUTPUT_PATH,
    L_15_TRAVEL_PLAN_OUTPUT_PATH,
    L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH,
    L_30_HOTEL_INFO,
    NATIONALITY_MAP,
    Q_GENERATED_BACKUP_SUFFIX,
    Q_OWN_THU_MOI_PREFIX,
    S2_GENERATED_THU_MOI_NAME,
    S2_THU_MOI_OUTPUT_PATH,
    SEX_MAP,
    TRAVEL_PLAN_21D,
    TRAVEL_PLAN_SOUTH,
    UNDER_18_HOTEL_INFO,
    VIETNAMESE_NAMES,
)
from flows.flow_payloads import build_L30_guest_names, invite_email
from generate_file import cv_info, file_init_info, flight_info, hotel_info, thumoi_info
from utils import ensure_data_folder_downloaded, format_date, get_today_parts, log_event, log_exception


# R2/local folders shared between applicants of the same family/company/school.
COMMON_DOC_FOLDERS = (
    "chung/khach_san",
    "chung/ve_may_bay",
    "chung/xac_nhan_tu_trung_tam_visa",
)
CV_DOC_FOLDERS = ("chung/xac_nhan_tu_trung_tam_visa",)


def _profile_hotels(ctx) -> list[dict[str, Any]]:
    """Hotels of a one-hotel profile (L15, or L30 in the South)."""
    return getattr(ctx.profile, "hotels", L_15_HOTEL_INFO)


def has_additional_names(ctx) -> bool:
    return bool(getattr(ctx, "addition_adults", []) or getattr(ctx, "addition_child", []))


def uses_under_18_hotel(profile, is_under_18: bool, additional: bool) -> bool:
    """Nanxing (UNDER_18_HOTEL_INFO) instead of the profile hotel.

    Profiles with ``additions_keep_hotel`` (South L30) keep their own hotel
    when there are additional names; Nanxing is then only for a lone minor.
    """
    if additional and getattr(profile, "additions_keep_hotel", False):
        return False
    return is_under_18 or additional


def _extend_unique_names(names: list[str], additions: list[str] | None) -> None:
    for name in additions or []:
        if name and name not in names:
            names.append(name)


def _sorted_unique_names(additions: list[str] | None) -> list[str]:
    return sorted({name.strip() for name in (additions or []) if name and name.strip()})


def _child_full_name(child: dict[str, Any]) -> str:
    family = str(
        child.get("childFamilyName", child.get("familyName", "")) or ""
    ).strip()
    given = str(child.get("childGivenName", child.get("firstName", "")) or "").strip()
    return " ".join(part for part in [family, given] if part).strip()


def _child_names(ctx) -> list[str]:
    names: list[str] = []
    for child in getattr(ctx, "children", []) or []:
        if isinstance(child, dict):
            full_name = _child_full_name(child)
            if full_name and full_name not in names:
                names.append(full_name)
    legacy_name = " ".join(
        part
        for part in [
            str(getattr(ctx, "childFamilyName", "") or "").strip(),
            str(getattr(ctx, "childGivenName", "") or "").strip(),
        ]
        if part
    ).strip()
    if legacy_name and legacy_name not in names:
        names.append(legacy_name)
    return names


def _companion_name(ctx) -> str:
    """Adult travelling with a minor: the payer, or a random Vietnamese name."""
    return ctx.payName if ctx.payName else random.choice(VIETNAMESE_NAMES).upper()


class DocumentStep:
    output_folder: str = ""

    async def render(self, ctx) -> None:
        raise NotImplementedError


class L15HotelBooking(DocumentStep):
    output_folder = L_15_HOTEL_OUTPUT_PATH

    async def render(self, ctx) -> None:
        additional = has_additional_names(ctx)
        adult_number = 0 if ctx.is_under_18 else 1
        child_number = 1 if ctx.is_under_18 else 0
        if additional:
            if not ctx.guest_name:
                ctx.guest_name = [ctx.vietnamese_name]
            adult_number += len(getattr(ctx, "addition_adults", []))
            child_number += len(getattr(ctx, "addition_child", []))
            _extend_unique_names(ctx.guest_name, ctx.addition_adults)
            _extend_unique_names(ctx.guest_name, ctx.addition_child)
            _extend_unique_names(ctx.guest_name, _child_names(ctx))
        elif ctx.is_under_18:
            print("under 18, generate hotel file with payName or random name")
            adult = _companion_name(ctx)
            if not ctx.guest_name:
                ctx.guest_name = [ctx.vietnamese_name, adult]
                print(f"guest_name: {ctx.guest_name}")
        if uses_under_18_hotel(ctx.profile, ctx.is_under_18, additional):
            hotel_info_item = UNDER_18_HOTEL_INFO[0]
        else:
            hotel_info_item = _profile_hotels(ctx)[ctx.hotel_type]
        hotel = hotel_info_item["documentName"]
        if not ctx.guest_name:
            ctx.guest_name = [ctx.vietnamese_name]

        payload = {
            "file_name": hotel,
            "names": ctx.guest_name,
            "first": ctx.m,
            "end": ctx.f,
            "type": "hotel",
            "is_under_18": ctx.is_under_18,
            "haveChildFlag": ctx.haveChildFlag,
            "adults_number": adult_number,
            "child_number": child_number,
            "has_additional_names": additional,
        }
        # Only the South hotel is priced in USD from constants; north payload unchanged.
        if "price_per_night_usd" in hotel_info_item:
            payload["hotel"] = hotel_info_item
        print(f"payload for hotel file: {payload}")
        try:
            await hotel_info.render_docx_template_output_pdf(
                payload, self.output_folder, ctx.input_passportNumber
            )
        except Exception as e:
            log_exception(e, {"event": "render_failed", "file": hotel})
            raise
        log_event({"step": "genenrate hotel file", "ok": "ok"})


class L30HotelBooking(DocumentStep):
    output_folder = L_15_HOTEL_OUTPUT_PATH

    async def render(self, ctx) -> None:
        ctx.guest_name = build_L30_guest_names(
            ctx.guest_name,
            ctx.vietnamese_name,
            ctx.addition_adults,
            ctx.addition_child,
        )
        payload = {
            "names": ctx.guest_name,
            "addition_adults": ctx.addition_adults,
            "addition_child": ctx.addition_child,
            "first": ctx.m,
            "type": "hotel",
            "is_under_18": ctx.is_under_18,
            "haveChildFlag": ctx.haveChildFlag,
        }
        try:
            await hotel_info.render_L30_hotel(
                payload, self.output_folder, ctx.input_passportNumber
            )
        except Exception as e:
            log_exception(e, {"event": "render_failed_L30"})
            raise
        log_event({"step": "genenrate hotel file", "ok": "ok"})


class FlightTicket(DocumentStep):
    """Round-trip ticket landing next to the hotel(s) of the travel info.

    ``three_cities``: arrive at the first L30 hotel city, leave from the last.
    """

    output_folder = L_15_TICKET_OUTPUT_PATH

    def __init__(self, three_cities: bool = False) -> None:
        self.three_cities = three_cities

    async def render(self, ctx) -> None:
        additional = has_additional_names(ctx)
        if ctx.ticket_names == []:
            ctx.ticket_names = self._passenger_names(ctx, additional)

        template = ctx.profile.flight_templates[ctx.flight_ticket]
        if self.three_cities:
            arrival_info = L_30_HOTEL_INFO[0]
            departure_info = L_30_HOTEL_INFO[-1]
        elif uses_under_18_hotel(ctx.profile, ctx.is_under_18, additional):
            arrival_info = departure_info = UNDER_18_HOTEL_INFO[0]
        else:
            arrival_info = departure_info = _profile_hotels(ctx)[ctx.hotel_type]
        if ctx.is_under_18 or additional:
            ctx.arrive_flight_number = ctx.arrive_flight_number[-4:]
            ctx.departure_flight_number = ctx.departure_flight_number[-4:]
        payload = {
            "file_name": template["name"],
            "arrive_flight_number": ctx.arrive_flight_number,
            "departure_flight_number": ctx.departure_flight_number,
            "arrvied_city": arrival_info.get("place_city"),
            "names": ctx.ticket_names,
            "arrived_iata_code": arrival_info.get("iata_code"),
            "first": ctx.m,
            "departure_iata_code": departure_info.get("iata_code"),
            "departure_city": departure_info.get("place_city"),
            "end": ctx.f,
            "type": "flight_ticket",
            # South L30 dates its ticket like L15 (see SouthL30Visa).
            "visa_type": getattr(ctx.profile, "flight_visa_type", ctx.visa_type),
        }
        await flight_info.render_flight_ticket_output_pdf(
            payload, self.output_folder, ctx.input_passportNumber
        )
        log_event({"step": "genenrate flight ticket file", "ok": "ok"})

    @staticmethod
    def _passenger_names(ctx, additional: bool) -> list[str]:
        if not additional:
            names = [ctx.vietnamese_name]
            if ctx.is_under_18:
                names.append(_companion_name(ctx))
            return names
        names = _sorted_unique_names(ctx.addition_adults)
        if ctx.vietnamese_name and ctx.vietnamese_name not in names:
            names.append(ctx.vietnamese_name)
        _extend_unique_names(names, _sorted_unique_names(ctx.addition_child))
        _extend_unique_names(names, _child_names(ctx))
        return names


class VisaCenterConfirmation(DocumentStep):
    """The "CV" confirmation form of the visa center, for the applicant only."""

    output_folder = L_15_VISA_CENTER_CONFIRMATION_OUTPUT_PATH

    async def render(self, ctx) -> None:
        ctx.ticket_names = [ctx.vietnamese_name]
        ocr = ctx.ocr_data.Response.Data
        today_yyyy, today_mm, today_dd = get_today_parts()
        payload = {
            "file_name": CV_DATA,
            "names": ctx.ticket_names,
            "visa_type_first": ctx.first_letter_visa_type,
            "visa_type_number": ctx.profile.cv_visa_type_number
            or ctx.last_letter_visa_type,
            "submit_year_yyyy": today_yyyy,
            "submit_month_mm": today_mm,
            "submit_day_dd": today_dd,
            "sex": SEX_MAP.get(ocr.sex, ""),
            "nationality": NATIONALITY_MAP.get(ocr.nationality, ""),
            "passportNo": ocr.passportNumber,
            "birth_date_dd_mm_yyyy": format_date(ocr.dateOfBirth),
            "expired_day_dd_mm_yyyy": format_date(ocr.dateOfExpiration),
            "passengers": getattr(ctx, "passengers", []),
            "passportNumber": ctx.passportNumber,
            "entries_type": ctx.entries_type,
            "apply_visa_validity": getattr(ctx, "apply_visa_validity", None)
            or APPLY_VISA_VALIDITY.get(ctx.first_letter_visa_type),
        }
        await cv_info.render_docx_template_output_pdf(
            payload, self.output_folder, ctx.input_passportNumber
        )
        log_event({"step": "genenrate CV file", "ok": "ok"})


class InvitationLetter(DocumentStep):
    """Invitation letter (thu moi) from the inviter given in the request."""

    def __init__(self, output_folder: str, template_name: str = "") -> None:
        self.output_folder = output_folder
        # "" = default choice in thumoi_info (Q_Template / guarantor template).
        self.template_name = template_name

    async def render(self, ctx) -> None:
        log_event(
            {
                "step": "generate invitation letter file",
                "ok": "ok",
                "file": self.template_name or "Q_Template.docx",
            }
        )
        try:
            await thumoi_info.render_thumoi_docx_output_pdf(
                ctx, self.output_folder, ctx.input_passportNumber, self.template_name
            )
        except Exception as e:
            log_exception(
                e, {"event": "render_failed", "file": self.template_name or "Q_Template.docx"}
            )
            raise


class QInvitationLetter(InvitationLetter):
    """Q1 / Q2 (both regions): like InvitationLetter. When the applicant sent their own letter
    (qthumoi_* files, put in the same folder by n8n), the one made from the
    template is renamed <name>_backup.pdf and pushed to R2 next to it, to use
    later if needed; the qthumoi letter is the one uploaded (UPLOAD_CONFIG Q1 / Q2, UPLOAD_CONFIG_SOUTH_Q1 / _Q2)."""

    async def render(self, ctx) -> None:
        passport = str(ctx.input_passportNumber or "").strip()
        ensure_data_folder_downloaded(passport)
        try:
            pdf_path = Path(
                await thumoi_info.render_thumoi_docx_output_pdf(
                    ctx, self.output_folder, passport, self.template_name
                )
            )
        except Exception as e:
            log_exception(e, {"event": "render_failed", "file": self.template_name})
            raise
        own_letters = sorted(
            f.name
            for f in pdf_path.parent.iterdir()
            if f.is_file() and f.name.lower().startswith(Q_OWN_THU_MOI_PREFIX)
        )
        if not own_letters:
            log_event({"step": "generate invitation letter file", "ok": "ok", "file": pdf_path.name})
            return
        backup = pdf_path.with_name(f"{pdf_path.stem}{Q_GENERATED_BACKUP_SUFFIX}.pdf")
        backup.unlink(missing_ok=True)
        pdf_path.rename(backup)
        key = f"{passport}/{self.output_folder.replace(chr(92), '/')}/{backup.name}"
        result = api_upload_r2_object(key, backup.read_bytes(), "application/pdf")
        if not result.get("ok"):
            raise RuntimeError(f"Failed to upload {key} to R2: {result.get('error')}")
        log_event(
            {
                "step": "generate invitation letter file",
                "ok": "ok",
                "file": backup.name,
                "r2_key": key,
                # The applicant's letter is uploaded, not this one.
                "own_letters": own_letters,
            }
        )


_ENTRIES_ZH = {"S": "一次", "D": "两次", "M": "多次"}
_SEX_ZH = {"1": "男", "2": "女", "M": "男", "F": "女"}


def _dmy(iso_text: Any) -> str:
    """ISO "2026-08-15" -> "15/08/2026"; "" when it is not an ISO date."""
    parts = str(iso_text or "").strip()[:10].split("-")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return ""
    return f"{parts[2]}/{parts[1]}/{parts[0]}"


def _relation_key(value: Any) -> str:
    """'Em gái' / 'EM GAI' -> 'em gai' (lowercase, no accents, single spaces)."""
    text = str(value or "").replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return " ".join(text.lower().split())


def _s_relative_context(ctx) -> dict[str, str]:
    """Values for S_MOI_NGUOI_THAN.docx that build_thumoi_context lacks.

    Inviter sex / birth date: those read by n8n from smoi_ruot_* (the inviter's
    own document, ctx.inviterSex "M"/"F" and ctx.inviterBirth yyyy-mm-dd);
    each one missing there comes from an 18-digit Chinese ID (blank for other
    IDs). Relation in Chinese as on the South COVA form (unknown: as given).
    Arrival / leave dates are the ones sent to the form (ctx.travel_info)."""
    inviter_sex = _SEX_ZH.get(str(getattr(ctx, "inviterSex", "") or "").strip().upper(), "")
    inviter_birth = _dmy(getattr(ctx, "inviterBirth", ""))
    id_card = str(getattr(ctx, "inviterIdCard", "") or "").strip().upper()
    if len(id_card) == 18 and id_card[:17].isdigit():
        inviter_birth = inviter_birth or f"{id_card[12:14]}/{id_card[10:12]}/{id_card[6:10]}"
        inviter_sex = inviter_sex or ("男" if int(id_card[16]) % 2 else "女")
    relation = str(getattr(ctx, "inviterRelation", "") or "").strip()
    ocr = getattr(getattr(getattr(ctx, "ocr_data", None), "Response", None), "Data", None)
    travel = getattr(ctx, "travel_info", None)
    return {
        "inviterSex": inviter_sex,
        "inviterBirth": inviter_birth,
        "inviterEmail": invite_email(getattr(ctx, "inviterPhone", "")),
        "inviterRelationZh": INVITER_RELATION_ZH_SOUTH.get(_relation_key(relation), relation),
        "sex": _SEX_ZH.get(str(getattr(ocr, "sex", "") or "").strip().upper(), ""),
        "birth": _dmy(getattr(ocr, "dateOfBirth", "")),
        "phone": str(getattr(ctx, "applicant_phone", "") or getattr(ctx, "phone", "") or ""),
        "email": str(getattr(ctx, "applicant_email", "") or ""),
        "arrival_date": _dmy(getattr(travel, "arrivalDate", "")),
        "leave_date": _dmy(getattr(travel, "leaveDate", "")),
        "entries_zh": _ENTRIES_ZH.get(
            str(getattr(ctx, "entries_type", "") or "").strip().upper(), "一次"
        ),
        "today": date.today().strftime("%d/%m/%Y"),
    }


class S2InvitationLetter(DocumentStep):
    """S2 invitation letter, both regions:
    - inviterRelation "CHONG SAP CUOI" (fiance): S2_Template_MN.docx;
    - otherwise: S_MOI_NGUOI_THAN.docx (visit a relative).
    The signature in tham-than/chu-ki (if any) replaces the "Image 1"
    placeholder on the inviter signature line (blank when there is none).

    Always generated as thumoi_generate.pdf in tham-than/thu-moi and pushed to
    R2 next to the applicant's files, to use later if needed. A letter the
    applicant already put in that folder still wins at upload (see the S2
    THU_MOI entry in UPLOAD_CONFIG / UPLOAD_CONFIG_SOUTH_S2)."""

    output_folder = S2_THU_MOI_OUTPUT_PATH
    fiance_template_name = "S2_Template_MN.docx"
    relative_template_name = "S_MOI_NGUOI_THAN.docx"
    default_stay_days = "30"

    async def render(self, ctx) -> None:
        passport = str(ctx.input_passportNumber or "").strip()
        days = str(getattr(ctx, "visa_duration", "") or "").strip()
        stay_days = days if days.isdigit() and int(days) > 0 else self.default_stay_days
        extra_context = {"stay_days": stay_days}
        if thumoi_info.is_fiance(ctx):
            template_name = self.fiance_template_name
        else:
            template_name = self.relative_template_name
            extra_context.update(_s_relative_context(ctx))
        try:
            pdf_path = await thumoi_info.render_thumoi_docx_output_pdf(
                ctx,
                self.output_folder,
                passport,
                template_name,
                output_name=f"{S2_GENERATED_THU_MOI_NAME}.pdf",
                use_signature=True,
                extra_context=extra_context,
            )
        except Exception as e:
            log_exception(e, {"event": "render_failed", "file": template_name})
            raise
        folder = Path(pdf_path).parent
        own_letters = [
            f.name
            for f in folder.iterdir()
            if f.is_file() and f.stem.lower() != S2_GENERATED_THU_MOI_NAME
        ]
        key = f"{passport}/{self.output_folder.replace(chr(92), '/')}/{Path(pdf_path).name}"
        result = api_upload_r2_object(
            key, Path(pdf_path).read_bytes(), "application/pdf"
        )
        if not result.get("ok"):
            raise RuntimeError(
                f"Failed to upload {key} to R2: {result.get('error')}"
            )
        log_event(
            {
                "step": "generate invitation letter file",
                "ok": "ok",
                "file": template_name,
                "r2_key": key,
                # Non-empty: the applicant's letter is uploaded, not this one.
                "own_letters": own_letters,
            }
        )


class Itinerary(DocumentStep):
    """Day-by-day travel plan matching the three L30 hotel stays."""

    output_folder = L_15_TRAVEL_PLAN_OUTPUT_PATH

    async def render(self, ctx) -> None:
        await file_init_info.render_init_pdf(
            {"file_name": TRAVEL_PLAN_21D, "first": ctx.m},
            self.output_folder,
            ctx.input_passportNumber,
        )
        log_event(
            {
                "step": "generate travel itinerary file",
                "ok": "ok",
                "file": TRAVEL_PLAN_21D,
            }
        )


class SouthItinerary(DocumentStep):
    """South only: day-by-day table for the one-hotel Guangzhou trip, same
    dates and hotel as the hotel booking and flight ticket."""

    output_folder = L_15_TRAVEL_PLAN_OUTPUT_PATH

    async def render(self, ctx) -> None:
        ocr = ctx.ocr_data.Response.Data
        await file_init_info.render_south_itinerary_pdf(
            {
                "file_name": TRAVEL_PLAN_SOUTH,
                "first": ctx.m,
                "name": ctx.vietnamese_name,
                "passport_no": ocr.passportNumber or ctx.passportNumber,
                # Same people as the visa center form: name + passport only.
                "passengers": getattr(ctx, "passengers", []) or [],
            },
            self.output_folder,
            ctx.input_passportNumber,
        )
        log_event(
            {"step": "generate travel itinerary file", "ok": "ok", "file": TRAVEL_PLAN_SOUTH}
        )
