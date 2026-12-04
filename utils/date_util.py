import random
from datetime import date, timedelta, datetime
from typing import List, Dict, Union
import re
import unicodedata


def year_month_str(d: date) -> str:
    return d.strftime("%Y-%m")


def iso_date_str(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def subtract_months(d: date, months: int) -> date:
    year, month = d.year, d.month - months
    while month <= 0:
        month += 12
        year -= 1
    return date(year, month, 1)


def work_experience_begin_date(register_date: date) -> str:
    months_back = random.randint(12, 24)
    return year_month_str(subtract_months(register_date, months_back))


def work_experience_end_date() -> str:
    return year_month_str(date.today())


def not_after_current_month(value: str, today: date | None = None) -> str:
    """A work date from the request (YYYY-MM-DD, YYYY-MM, DD/MM/YYYY...) that is
    after the current month becomes the current year-month (YYYY-MM): the form
    does not accept a future date. Other values are returned unchanged."""
    import re

    text = str(value or "").strip()
    today = today or date.today()
    m = re.match(r"^(\d{4})[-/.](\d{1,2})(?:[-/.]\d{1,2})?$", text) \
        or re.match(r"^(?:\d{1,2}[-/.])?(\d{1,2})[-/.](\d{4})$", text)
    if not m:
        return text
    if len(m.group(1)) == 4:
        year, month = int(m.group(1)), int(m.group(2))
    else:
        month, year = int(m.group(1)), int(m.group(2))
    if (year, month) > (today.year, today.month):
        return year_month_str(today)
    return text


def monday_and_friday_skip_x_weeks(d: date, x: int):
    # Monday of the week that contains d
    monday = d - timedelta(days=d.weekday())  # weekday(): Mon=0..Sun=6
    # Skip 4 weeks forward
    monday += timedelta(weeks=x)
    friday = monday + timedelta(days=x)
    return monday, friday


def parse_date(date_str: str):
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


_MONTHS = "JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC"
# (pattern, order of the groups). Same rules as toIsoDate in the n8n nodes.
_DATE_PATTERNS = [
    (re.compile(pattern), order)
    for pattern, order in (
        (r"^(\d{4}) ?[-/. 年] ?(\d{1,2}) ?[-/. 月] ?(\d{1,2}) ?日?(?:[T ]\d{1,2}:.*)?$", "ymd"),
        (r"^(\d{4})(\d{2})(\d{2})$", "ymd"),
        (r"^(\d{4}) ?[-/. 年] ?(\d{1,2}) ?月?$", "ym"),
        (r"^(\d{4}) ?年?$", "y"),
        (r"^(\d{1,2}) ?[-/. ] ?(\d{1,2}) ?[-/. ] ?(\d{4})$", "dmy"),
        (r"^(\d{1,2}) ?[-/. ] ?(\d{4})$", "my"),
        (r"^(?:NGAY )?(\d{1,2})[ ,]*(?:THANG|THG|TH)\.? ?(\d{1,2})[ ,]*(?:NAM )?(\d{4})$", "dmy"),
        (r"^(?:THANG|THG|TH)\.? ?(\d{1,2})[ ,]*(?:NAM )?(\d{4})$", "my"),
        (
            r"^(\d{1,2}) ?(?:ST|ND|RD|TH)?[^A-Z0-9]*(?:(?:DAY )?OF )?(?:\d{1,2} ?月[ /]*)?"
            rf"({_MONTHS})[A-Z]*[^0-9]*(\d{{4}})$",
            "dmy",
        ),
        (rf"^({_MONTHS})[A-Z]*[^A-Z0-9]*(\d{{1,2}}) ?(?:ST|ND|RD|TH)?[^A-Z0-9]*(\d{{4}})$", "mdy"),
        (rf"^({_MONTHS})[A-Z]*[^A-Z0-9]*(\d{{4}})$", "my"),
        (rf"^(\d{{4}})[^A-Z0-9]*({_MONTHS})[A-Z]*[^A-Z0-9]*(\d{{1,2}}) ?(?:ST|ND|RD|TH)?$", "ymd"),
    )
]


def to_iso_date(value) -> str:
    """Any usual way to write a date ("9 TH MAY 1955", "09/05/1955",
    "ngày 9 tháng 5 năm 1955", "1955年5月9日"...) as yyyy-mm-dd. A missing or 00
    day/month becomes 01. Text that is not a date gives ""."""
    text = unicodedata.normalize("NFD", str(value or ""))
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = re.sub(r"\s+", " ", text.replace("đ", "d").replace("Đ", "D").upper()).strip(" .,;:")
    for pattern, order in _DATE_PATTERNS:
        m = pattern.match(text)
        if not m:
            continue
        parts = dict(zip(order, m.groups()))
        month = parts.get("m", "0")
        if not month.isdigit():
            month = _MONTHS.split("|").index(month) + 1
        try:
            return date(int(parts["y"]), int(month) or 1, int(parts.get("d", 0)) or 1).isoformat()
        except ValueError:
            return ""
    return ""


def format_date(date_text):
    return datetime.strptime(date_text, "%Y-%m-%d").strftime("%d.%m.%Y")


def get_today_parts():
    today = datetime.today()

    today_yyyy = today.strftime("%Y")
    today_mm = today.strftime("%m")
    today_dd = today.strftime("%d")

    return today_yyyy, today_mm, today_dd


def age(date_str: str) -> int:
    birth_date = parse_date(date_str)

    today = date.today()

    years = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        years -= 1

    return years


def is_under_18(date_str: str) -> bool:
    return age(date_str) < 18


def retirement_age_months(sex: str | None, year: int | None = None) -> int:
    """Legal retirement age in months for ``sex`` ("1"/"2") in ``year``."""
    from constants import (
        RETIREMENT_AGE_BASE_YEAR,
        RETIREMENT_AGE_FEMALE_MONTHS,
        RETIREMENT_AGE_MALE_MONTHS,
    )

    start, step, final = (
        RETIREMENT_AGE_FEMALE_MONTHS
        if str(sex or "").strip() == "2"
        else RETIREMENT_AGE_MALE_MONTHS
    )
    years_passed = max(0, (year or date.today().year) - RETIREMENT_AGE_BASE_YEAR)
    return min(start + step * years_passed, final)


def is_retired(date_str: str, sex: str | None) -> bool:
    """True when the age today has reached the retirement age for ``sex``."""
    birth_date = parse_date(date_str)
    if birth_date is None:
        return False
    today = date.today()
    age_months = (today.year - birth_date.year) * 12 + today.month - birth_date.month
    if today.day < birth_date.day:
        age_months -= 1
    return age_months >= retirement_age_months(sex, today.year)


# đang ở trong utils/date_util.py (hoặc module utils có date_util),
# nên gọi thẳng iso_date_str(...) không cần truyền date_util vào.


def build_three_stays(arrival_date: Union[date]) -> List[Dict[str, str]]:
    """
    Quy luật:
      - Chặng 1: 6 đêm  -> leave = arrival + 6 ngày
      - Chặng 2: 7 đêm  -> leave = arrival + 7 ngày
      - Chặng 3: 7 đêm  -> leave = arrival + 7 ngày
      - arrival chặng sau = leave chặng trước
    """
    nights = [6, 7, 7]
    stays: List[Dict[str, str]] = []

    cur_arrival = arrival_date
    for i, n in enumerate(nights, start=1):
        cur_leave = cur_arrival + timedelta(days=n)
        stays.append(
            {
                "sort": str(i),
                "arrivalDate": iso_date_str(cur_arrival),
                "leaveDate": iso_date_str(cur_leave),
            }
        )
        cur_arrival = cur_leave

    return stays


def get_end_date(start: date, duration: str) -> date:
    """
    duration ví dụ:
    3W1D
    2W6D
    4W
    10D
    """

    weeks = 0
    days = 0

    m = re.search(r"(\d+)W", duration)
    if m:
        weeks = int(m.group(1))

    m = re.search(r"(\d+)D", duration)
    if m:
        days = int(m.group(1))

    return start + timedelta(days=weeks * 7 + days)
