"""ImmD code tables for form 1003A (built by scripts/hk_extract_codes.py) and lookups by name."""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

CODES_PATH = Path(__file__).resolve().parent / "codes" / "immd_codes.json"
BLANK_FORM_PATH = Path(__file__).resolve().parent / "templates" / "form1003A_blank.json"

# Names people (or the AI) write -> ImmD code. ImmD lists Mainland China as TWP, Taiwan as TWN.
COUNTRY_ALIASES = {
    "CHINA": "TWP", "MAINLAND": "TWP", "MAINLAND CHINA": "TWP", "PRC": "TWP", "TRUNG QUOC": "TWP",
    "TAIWAN": "TWN", "DAI LOAN": "TWN",
    "HONG KONG": "DHK", "HONGKONG": "DHK",
    "MACAO": "MSP", "MACAU": "MSP",
    "VIET NAM": "VNM", "VIETNAM": "VNM",
    "SOUTH KOREA": "KOR", "KOREA": "KOR", "HAN QUOC": "KOR",
    "USA": "USA", "UNITED STATES": "USA", "MY": "USA",
    "UK": "GBR", "UNITED KINGDOM": "GBR", "ANH": "GBR",
    "NHAT BAN": "JPN", "THAI LAN": "THA", "SINGAPORE": "SGP",
}


@lru_cache(maxsize=1)
def codes() -> dict:
    with open(CODES_PATH, encoding="utf-8") as f:
        return json.load(f)


def blank_form() -> dict:
    """A fresh copy of the drawFormA body with every value cleared."""
    with open(BLANK_FORM_PATH, encoding="utf-8") as f:
        return json.load(f)


def _normalize(name: str) -> str:
    text = unicodedata.normalize("NFD", name or "")
    text = "".join(c for c in text if unicodedata.category(c) != "Mn").replace("Đ", "D").replace("đ", "d")
    text = re.sub(r"[^A-Za-z0-9 ]+", " ", text).upper()
    return re.sub(r"\s+", " ", text).strip()


def _lookup(list_name: str, name_or_code: str) -> str:
    table = codes()[list_name]
    raw = (name_or_code or "").strip()
    by_code = {item["code"]: item["code"] for item in table}
    if raw in by_code:
        return raw
    wanted = _normalize(raw)
    if not wanted:
        return ""
    alias = COUNTRY_ALIASES.get(wanted)
    if alias and alias in by_code:
        return alias
    for item in table:
        if _normalize(item["name"]) == wanted:
            return item["code"]
    return ""


def visit_country_code(name_or_code: str) -> str:
    """Code for visitCountries1..3 ("" when unknown)."""
    return _lookup("visit_countries", name_or_code)


def companion_country_code(name_or_code: str) -> str:
    """Code for compCountries1..8 ("" when unknown)."""
    return _lookup("companion_countries", name_or_code)


def nationality_code(name_or_code: str) -> str:
    """Code for nationality ("" when unknown)."""
    return _lookup("nationality", name_or_code)


def radio_values(field: str) -> list[str]:
    return [o["value"] for o in codes()["radios"].get(field, [])]


def max_length(field: str) -> int | None:
    return codes()["maxlength"].get(field)
