"""Hotel address as ImmD's "Within Hong Kong" standard address (docs/hk_spec.md 8, accommodationAddress).

The ImmD page looks the address up in the government address service (the same GET the browser makes,
no ticket, no cookie) and sends the chosen result as `adiAddress`; without its `refCSUid` the page refuses
the address. Here: look up the hotel address, keep the result whose building is the hotel and whose street is
in the address; none -> None, and the form falls back to "Other Address" (free text, accepted by ImmD).
"""
from __future__ import annotations

import re
from functools import lru_cache
from urllib.parse import quote

import requests

from hk.immd_client import CLIENT_PAGE, USER_AGENT, WEB

LOOKUP_URL = WEB + "/common-services/cdsapi2/rest/api/addresslookup/"
TIMEOUT = 15


class AddressLookupError(Exception):
    pass


def _norm(text: str | None) -> str:
    return " ".join(re.sub(r"[^0-9A-Z]+", " ", (text or "").upper()).split())


@lru_cache(maxsize=64)
def _lookup_cached(query: str) -> tuple[dict, ...]:
    try:
        res = requests.get(LOOKUP_URL + quote(query, safe=""), timeout=TIMEOUT, headers={
            "User-Agent": USER_AGENT, "Accept": "*/*", "Referer": CLIENT_PAGE + "form1003A"})
    except (requests.ConnectionError, requests.Timeout) as exc:
        raise AddressLookupError(f"không kết nối được ({exc.__class__.__name__})") from exc
    if res.status_code != 200:
        raise AddressLookupError(f"HTTP {res.status_code}")
    try:
        items = res.json().get("structuredAddressDetails") or []
    except (ValueError, AttributeError) as exc:
        raise AddressLookupError("dữ liệu trả về không phải JSON") from exc
    return tuple(i for i in items if isinstance(i, dict))


def lookup(query: str) -> list[dict]:
    """Results of the address service for this text (as the page shows them, best first)."""
    query = " ".join((query or "").split())
    return [dict(i) for i in _lookup_cached(query)] if query else []


def pick(results: list[dict], hotel: str, address: str) -> dict | None:
    """The result whose building name is the hotel and whose street (with the number, when it has one)
    is in the address. Several branches of a chain share a name: the street tells them apart."""
    name, addr = _norm(hotel), f" {_norm(address)} "
    for r in results:
        eng = r.get("engPremisesAddress") or {}
        if not r.get("refCSUid") or not eng.get("fullAddress"):
            continue
        if _norm(eng.get("buildingName")) != name:
            continue
        street = eng.get("engStreet") or {}
        street_name, number = _norm(street.get("streetName")), _norm(street.get("buildingNoFrom"))
        if street_name and f" {street_name} " not in addr:
            continue
        if number and street_name and f" {number} {street_name} " not in addr:
            continue
        return r
    return None


def find_hotel(hotel: str, address: str) -> dict | None:
    """Standard address of the hotel: looked up by its address, then by its name. Raises AddressLookupError."""
    for query in (address, hotel):
        found = pick(lookup(query), hotel, address)
        if found:
            return found
    return None


def standard_address(adi: dict) -> dict:
    """accommodationAddress as the ImmD page sends it for "Within Hong Kong", English, no floor / unit
    (the room is not known when applying)."""
    full = adi["engPremisesAddress"]["fullAddress"]
    return {"addrFmt": "S", "langInd": "E", "unitDescptr": "", "floorDescn": None, "unit": None,
            "addrLine1": None, "addrLine2": None, "addrLine3": None,
            "addrDisplay": full, "fullAddress": full, "adiAddress": adi}
