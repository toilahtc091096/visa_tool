from dataclasses import asdict
from typing import Any, Dict, Tuple

import httpx

from models import GetDraftListBody, GetDraftListResult
from utils import build_get_draft_headers

from constants import (
    BASE_URL
)

async def api_get_draft(
    client: httpx.AsyncClient,
    token: str,
    tmp_secret: str,
    body: GetDraftListBody,
) -> Tuple[bool, Dict[str, Any]]:
    url = f"{BASE_URL}/GetDraftList"
    headers = build_get_draft_headers(token, tmp_secret)
    payload = asdict(body)

    try:
        resp = await client.post(url, headers=headers, json=payload)
        data = (
            resp.json()
            if resp.headers.get("content-type", "").startswith("application/json")
            else {"raw": resp.text}
        )

        ok = resp.status_code in (200, 201)
        result = GetDraftListResult.from_dict(data) if ok else None
        response = asdict(result) if result is not None else data
        if result is not None and isinstance(data, dict):
            raw = data.get("Response")
            # keep what the parsed result drops: COVA's business error (HTTP 200 +
            # Response.Error, e.g. an expired token) and whether Data came back at all
            if isinstance(raw, dict) and raw.get("Error"):
                response["Response"]["Error"] = raw["Error"]
            if not isinstance(raw, dict) or not isinstance(raw.get("Data"), dict):
                response["Response"]["_no_data"] = True

        return ok, {
            "status_code": resp.status_code,
            "response": response,
            "request": {
                "url": url,
                "headers": {"Authorization": "Bearer ***", "X-Tmp-Secret": "***"},
                "json": payload,
            },
        }
    except Exception as e:
        return False, {
            "status_code": None,
            "error": repr(e),
            "request": {
                "url": url,
                "headers": {"Authorization": "Bearer ***", "X-Tmp-Secret": "***"},
                "json": payload,
            },
        }
 

async def api_list_all_drafts(
    client: httpx.AsyncClient,
    token: str,
    tmp_secret: str,
    page_size: int = 50,
    max_pages: int = 40,
) -> Tuple[bool, list[dict[str, Any]], str]:
    """Every draft (待提交) of the account, all pages, as COVA sends them (raw dicts: applyid,
    name, and the passport field if COVA sends one). Returns (ok, items, error)."""
    url = f"{BASE_URL}/GetDraftList"
    headers = build_get_draft_headers(token, tmp_secret)
    items: list[dict[str, Any]] = []
    for page in range(1, max_pages + 1):
        payload = asdict(GetDraftListBody(PageNumber=page, PageSize=page_size))
        try:
            resp = await client.post(url, headers=headers, json=payload)
            data = resp.json()
        except Exception as e:  # noqa: BLE001
            return False, items, repr(e)
        raw = data.get("Response") if isinstance(data, dict) else None
        if resp.status_code not in (200, 201) or not isinstance(raw, dict):
            return False, items, f"HTTP {resp.status_code}"
        if raw.get("Error"):
            return False, items, str(raw["Error"])
        body = raw.get("Data") if isinstance(raw.get("Data"), dict) else {}
        rows = [x for x in (body.get("list") or []) if isinstance(x, dict)]
        items.extend(rows)
        try:
            total = int(body.get("total") or 0)
        except (TypeError, ValueError):
            total = 0
        if not rows or len(rows) < page_size or (total and len(items) >= total):
            break
    return True, items, ""
