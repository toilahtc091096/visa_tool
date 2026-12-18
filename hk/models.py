"""Hong Kong case JSON (n8n -> server, docs/hk_spec.md section 7) and the /run-hk request."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

_DATE_RE = re.compile(r"^\d{2}/\d{2}/\d{4}$")

# Kind of file (set by n8n) -> ImmD upload slot. Rules: docs/hk_spec.md section 3.
INCOME_KINDS = {"hdld", "qd_bo_nhiem", "xn_cong_viec", "gpkd", "qd_huu", "the_huu", "so_luong_huu",
                "the_hs_sv", "xn_dang_hoc", "xn_nhan_than", "so_yeu_ly_lich", "luong"}
DEPOSIT_KINDS = {"so_tiet_kiem", "xn_so_du"}
VISIT_KINDS = {"visa_cu", "dau_xnc"}
LEAVE_KINDS = {"don_nghi"}          # leave request: trip dates (HK-F6), uploaded with the job proof
OTHER_KINDS = {"cccd_truoc", "cccd_sau", "cccd", "ket_hon", "khai_sinh", "dat_phong", "lich_trinh", "khac", "cv"}
FILE_KINDS = {"passport", "photo", "ve"} | INCOME_KINDS | DEPOSIT_KINDS | VISIT_KINDS | LEAVE_KINDS | OTHER_KINDS


def parse_date(value: str) -> date:
    return datetime.strptime(value, "%d/%m/%Y").date()


def _check_date(value: str) -> str:
    value = (value or "").strip()
    if not _DATE_RE.match(value):
        raise ValueError("ngày phải dạng DD/MM/YYYY")
    parse_date(value)
    return value


def _safe_file_name(value: str) -> str:
    """A plain file name inside the case folder (no path)."""
    value = (value or "").strip()
    if not value or "/" in value or "\\" in value or value.startswith("."):
        raise ValueError("tên file không hợp lệ")
    return value


def _upper(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).upper()


class Applicant(BaseModel):
    surname: str
    given_names: str
    sex: Literal["M", "F"]
    dob: str
    place_of_birth: str
    nationality: str = "VNM"
    passport_no: str
    passport_issue: str
    passport_expiry: str
    passport_place: str
    email: str
    phone: str
    phone_country: str = "84"
    marital: Literal["B", "M", "S", "D", "W", "O"]
    marital_other: str = ""
    address_lines: list[str] = Field(min_length=1, max_length=3)

    _dates = field_validator("dob", "passport_issue", "passport_expiry")(_check_date)

    @field_validator("surname", "given_names", "place_of_birth", "passport_no", "passport_place")
    @classmethod
    def _caps(cls, v: str) -> str:
        v = _upper(v)
        if not v:
            raise ValueError("không được trống")
        return v

    @field_validator("address_lines")
    @classmethod
    def _lines(cls, v: list[str]) -> list[str]:
        lines = [_upper(x) for x in v if (x or "").strip()]
        if not lines:
            raise ValueError("thiếu địa chỉ")
        return lines

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = (v or "").strip().lower()          # the HAR sends it as typed (lower case)
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
            raise ValueError("email không hợp lệ")
        return v


class Job(BaseModel):
    customer_group: Literal["employee", "business", "retired", "student", "freelance"] = "employee"
    occupation: str
    employer_name: str = ""
    employer_address_lines: list[str] = Field(default_factory=list, max_length=3)
    salary_vnd_avg: int | None = None
    deposit_vnd: int | None = None

    @field_validator("occupation", "employer_name")
    @classmethod
    def _caps(cls, v: str) -> str:
        return _upper(v)

    @field_validator("employer_address_lines")
    @classmethod
    def _lines(cls, v: list[str]) -> list[str]:
        return [_upper(x) for x in v if (x or "").strip()]


class PreviousHk(BaseModel):
    date: str
    purpose: str = "VISIT"
    _d = field_validator("date")(_check_date)


class PreviousVisit(BaseModel):
    date: str
    country: str            # name ("JAPAN", "Trung Quốc") or ImmD code ("JPN", "TWP")
    _d = field_validator("date")(_check_date)


class Companion(BaseModel):
    surname: str
    given_names: str
    sex: Literal["M", "F"]
    dob: str
    nationality: str = "VNM"
    relation: str
    _d = field_validator("dob")(_check_date)

    @field_validator("surname", "given_names", "relation")
    @classmethod
    def _caps(cls, v: str) -> str:
        return _upper(v)


class Trip(BaseModel):
    entry_date: str
    days: int = Field(ge=1, le=99)
    journeys: Literal["S", "D", "T", "M"] = "S"
    tour: bool = False
    accommodation: str
    accommodation_address: str
    # Standard address of the hotel (hk/address.py), set by /run-hk; None -> sent as "Other Address"
    accommodation_adi: dict | None = None
    flight_arr: str = ""
    flight_dep: str = ""
    itinerary: str = ""
    previous_hk: list[PreviousHk] = Field(default_factory=list, max_length=3)
    previous_visits: list[PreviousVisit] = Field(default_factory=list, max_length=3)
    companions: list[Companion] = Field(default_factory=list, max_length=8)

    _d = field_validator("entry_date")(_check_date)

    @field_validator("accommodation", "accommodation_address", "flight_arr", "flight_dep")
    @classmethod
    def _caps(cls, v: str) -> str:
        return _upper(v)


class CaseFile(BaseModel):
    name: str               # file name inside the case folder
    kind: str               # see FILE_KINDS; "cv" = passport of a companion
    visit_index: int = Field(default=1, ge=1, le=3)    # visa_cu / dau_xnc: which previous visit it proves

    _n = field_validator("name")(lambda v: _safe_file_name(v))

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str) -> str:
        v = (v or "").strip().lower()
        if v not in FILE_KINDS:
            raise ValueError(f"loại file không biết: {v}")
        return v


class SignatureFile(BaseModel):
    name: str
    _n = field_validator("name")(lambda v: _safe_file_name(v))


class HkCase(BaseModel):
    job_id: str = ""
    house: str = ""
    applicant: Applicant
    job: Job
    trip: Trip
    files: list[CaseFile]
    signature: SignatureFile


class EditInfo(BaseModel):
    """Edit an application saved on ImmD (Save and Exit, not submitted) instead of making a new one
    (docs/hk_spec.md 6.7.2). Found with ref_no + case.applicant.dob; files already on ImmD with the same
    name and slot are kept, unless listed in reupload."""
    ref_no: str
    reupload: list[str] = Field(default_factory=list)

    @field_validator("ref_no")
    @classmethod
    def _ref(cls, v: str) -> str:
        v = (v or "").strip()
        if not (v.isdigit() and 6 <= len(v) <= 12):
            raise ValueError("ref_no là dãy số ImmD trả khi lưu (Temporary Application Reference Number)")
        return v


class RunHkRequest(BaseModel):
    """Body of POST /run-hk. Files come from r2_folder (bucket of this instance) or, to test, local_folder."""
    session_id: str = ""
    dry_run: bool = True
    r2_folder: str = ""
    local_folder: str = ""
    edit: EditInfo | None = None
    case: HkCase

    @model_validator(mode="after")
    def _source(self):
        if bool(self.r2_folder) == bool(self.local_folder):
            raise ValueError("cần đúng một trong r2_folder / local_folder")
        if not self.dry_run and not self.session_id:
            raise ValueError("chạy thật cần session_id (mở ở /web/hk)")
        return self
