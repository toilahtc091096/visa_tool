"""Admin reports on /web: records of ALL houses (no current-house filter, on purpose).

Read only. A record counts for the day it was first created (created_at, in
Vietnam time) and for the person who ran it first (staff_code).
"""

from __future__ import annotations

import os
from datetime import date
from typing import Any

from psycopg2.extras import RealDictCursor

from database.connection import get_connection

UNKNOWN_STAFF = "_none"  # filter value for records without a staff (before staff was recorded)
UNKNOWN_AGENCY = "_none"  # filter value for records without an agency

# Status groups shown in the report.
APPROVED = ("approved",)
REJECTED = ("rejected", "cancelled")
DRAFT = ("draft",)
# Pseudo status filter: records whose reason (rejectReason from the sync) is not empty,
# whatever their status: something went wrong with them.
HAS_REASON = "_reason"
# Approved records split by the reason: none = approved straight away, some = approved
# after something went wrong.
APPROVED_CLEAN = "_approved_clean"
APPROVED_REASON = "_approved_reason"


def _tz() -> str:
    return os.getenv("APP_TIMEZONE", "").strip() or "Asia/Ho_Chi_Minh"


def build_filters(filters: dict[str, Any]) -> tuple[str, list[Any]]:
    """WHERE clause (starting with WHERE) and params for the admin filters.

    filters: date_from, date_to (date or "YYYY-MM-DD"), staff (code or "_none"),
    house, visa_code (prefix of visa_type: "L" matches L15 and L30), status, q
    (passport number or name, partial).
    """
    where = ["TRUE"]
    params: list[Any] = []
    day = "(vr.created_at AT TIME ZONE %s)::date"
    if filters.get("date_from"):
        where.append(f"{day} >= %s")
        params += [_tz(), _as_date(filters["date_from"])]
    if filters.get("date_to"):
        where.append(f"{day} <= %s")
        params += [_tz(), _as_date(filters["date_to"])]
    staff = str(filters.get("staff") or "").strip()
    if staff == UNKNOWN_STAFF:
        where.append("vr.staff_code = ''")
    elif staff:
        where.append("vr.staff_code = %s")
        params.append(staff.upper())
    house = str(filters.get("house") or "").strip()
    if house:
        where.append("vr.house = %s")
        params.append(house.upper())
    visa_code = str(filters.get("visa_code") or "").strip()
    if visa_code:
        where.append("vr.visa_type LIKE %s")
        params.append(visa_code.upper().replace("%", "").replace("_", "") + "%")
    status = str(filters.get("status") or "").strip()
    if status == HAS_REASON:
        where.append(f"{_REJECT_REASON} <> ''")
    elif status in (APPROVED_CLEAN, APPROVED_REASON):
        where.append(f"vr.status = ANY(%s) AND {_REJECT_REASON} {'=' if status == APPROVED_CLEAN else '<>'} ''")
        params.append(list(APPROVED))
    elif status:
        where.append("vr.status = %s")
        params.append(status)
    vip = str(filters.get("vip") or "").strip()
    if vip in ("1", "0"):
        where.append("vr.is_vip" if vip == "1" else "NOT vr.is_vip")
    agency = str(filters.get("agency") or "").strip()
    if agency == UNKNOWN_AGENCY:
        where.append("vr.agency_id IS NULL")
    elif agency:
        # Agencies are per house: one code can exist in several houses -> match by code.
        where.append("vr.agency_id IN (SELECT id FROM agencies WHERE code = %s)")
        params.append(agency.upper())
    q = str(filters.get("q") or "").strip()
    if q:
        where.append("(vr.passport_number ILIKE %s OR vr.full_name ILIKE %s OR vr.application_code ILIKE %s)")
        like = "%" + q.replace("%", "").replace("_", "") + "%"
        params += [like, like, like]
    return "WHERE " + " AND ".join(where), params


def _as_date(value: Any) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip())


def _fetch_all(sql: str, params: list[Any]) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(sql, params)
                return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def count_by_staff_day(filters: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per (day, staff, house): total and counts per status group."""
    where, params = build_filters(filters)
    sql = f"""
        SELECT (vr.created_at AT TIME ZONE %s)::date AS day,
               vr.staff_code,
               vr.house,
               COUNT(*) AS total,
               COUNT(*) FILTER (WHERE vr.status = ANY(%s)) AS draft,
               COUNT(*) FILTER (WHERE vr.status = ANY(%s)) AS approved,
               COUNT(*) FILTER (WHERE vr.status = ANY(%s) AND {_REJECT_REASON} = '') AS approved_clean,
               COUNT(*) FILTER (WHERE vr.status = ANY(%s)) AS rejected,
               COUNT(*) FILTER (WHERE {_REJECT_REASON} <> '') AS has_reason
        FROM visa_registrations vr
        {where}
        GROUP BY 1, 2, 3
        ORDER BY 1 DESC, 2, 3
    """
    rows = _fetch_all(sql, [_tz(), list(DRAFT), list(APPROVED), list(APPROVED), list(REJECTED), *params])
    for row in rows:
        row["day"] = row["day"].isoformat()
        for key in ("total", "draft", "approved", "approved_clean", "rejected", "has_reason"):
            row[key] = int(row[key])
        row["approved_reason"] = row["approved"] - row["approved_clean"]
        row["in_progress"] = row["total"] - row["draft"] - row["approved"] - row["rejected"]
    return rows


_REJECT_REASON = "COALESCE(vr.payload->'sync'->'matched_row'->>'rejectReason', '')"
# Statuses sort in the order a record goes through them, not by their English name.
_STATUS_ORDER = ("draft", "submitted", "pending_review", "under_review", "needs_fix",
                 "approved", "rejected", "cancelled")
# Columns the record list can be sorted by (fixed SQL: the request only picks a key).
RECORD_SORTS = {
    "created": "vr.created_at",
    "house": "NULLIF(vr.house, '')",
    "staff": "NULLIF(vr.staff_code, '')",
    "name": "NULLIF(UPPER(vr.full_name), '')",
    "passport": "NULLIF(vr.passport_number, '')",
    "visa": "NULLIF(vr.visa_type, '')",
    "status": "array_position(ARRAY[" + ", ".join(f"'{x}'" for x in _STATUS_ORDER) + "]::text[], vr.status::text)",
    "reason": f"NULLIF({_REJECT_REASON}, '')",
    "code": "NULLIF(vr.application_code, '')",
    "agency": "NULLIF(a.code, '')",
    "vip": "vr.is_vip",
}


def record_order(sort: str = "", direction: str = "") -> str:
    """ORDER BY of the record list: empty values last, then newest first. Unknown sort = newest first."""
    newest = "vr.created_at DESC, vr.id DESC"
    way = "ASC" if str(direction).lower() == "asc" else "DESC"
    if sort not in RECORD_SORTS:
        return newest
    if sort == "created":
        return f"vr.created_at {way}, vr.id {way}"
    return f"{RECORD_SORTS[sort]} {way} NULLS LAST, {newest}"


_STARRED = "EXISTS (SELECT 1 FROM web_stars ws WHERE ws.username = %s AND ws.registration_id = vr.id)"


def _record_filters(filters: dict[str, Any], username: str) -> tuple[str, list[Any]]:
    """build_filters + "star" = "1": only the records this web user starred (web_stars)."""
    where, params = build_filters(filters)
    if str(filters.get("star") or "").strip() == "1" and username:
        where += f" AND {_STARRED}"
        params = [*params, username]
    return where, params


def list_records(filters: dict[str, Any], limit: int = 50, offset: int = 0,
                 sort: str = "", direction: str = "", username: str = "") -> dict[str, Any]:
    """Records of the filters; ``username``: the web user, for the "starred" flag of each row
    and the "star" filter."""
    where, params = _record_filters(filters, username)
    limit = max(1, min(int(limit), 500))
    offset = max(0, int(offset))
    sql = f"""
        SELECT vr.id, vr.created_at, vr.updated_at, vr.house, vr.staff_code, vr.job_id,
               vr.full_name, vr.passport_number, vr.visa_type, vr.status,
               vr.application_code, vr.first_applyid, vr.is_vip, a.code AS agency_code,
               {_REJECT_REASON} AS reject_reason, {_STARRED} AS starred,
               COUNT(*) OVER () AS total_count
        FROM visa_registrations vr
        LEFT JOIN agencies a ON a.id = vr.agency_id
        {where}
        ORDER BY {record_order(sort, direction)}
        LIMIT %s OFFSET %s
    """
    rows = _fetch_all(sql, [username, *params, limit, offset])
    total = int(rows[0]["total_count"]) if rows else 0
    if not rows and offset:
        total = count_records(filters, username)
    items = []
    for row in rows:
        row.pop("total_count", None)
        for key in ("created_at", "updated_at"):
            row[key] = row[key].isoformat() if row.get(key) else ""
        row["is_vip"] = 1 if row.get("is_vip") else 0
        row["starred"] = 1 if row.get("starred") else 0
        row["agency_code"] = row.get("agency_code") or ""
        items.append(row)
    return {"total": total, "items": items, "limit": limit, "offset": offset}


def count_records(filters: dict[str, Any], username: str = "") -> int:
    where, params = _record_filters(filters, username)
    rows = _fetch_all(f"SELECT COUNT(*) AS n FROM visa_registrations vr {where}", params)
    return int(rows[0]["n"]) if rows else 0


def list_staff_codes() -> list[str]:
    """Staff codes seen on records or web accounts, for the filter."""
    sql = """
        SELECT staff_code FROM visa_registrations WHERE staff_code <> ''
        UNION
        SELECT staff_code FROM web_users WHERE staff_code <> ''
        ORDER BY 1
    """
    return [row["staff_code"] for row in _fetch_all(sql, [])]


def list_agencies(staff: str = "") -> list[dict[str, Any]]:
    """Agency codes for the filter (codes are per house; the same code in two houses is one entry).
    ``staff``: only the agencies of that person's records."""
    only = """WHERE EXISTS (SELECT 1 FROM visa_registrations vr
                      WHERE vr.agency_id = a.id AND vr.staff_code = %s)""" if staff else ""
    sql = f"""
        SELECT a.code,
               MIN(NULLIF(a.name, '')) AS name,
               ARRAY_AGG(DISTINCT a.house ORDER BY a.house) AS houses
        FROM agencies a
        {only}
        GROUP BY a.code
        ORDER BY a.code
    """
    rows = _fetch_all(sql, [staff] if staff else [])
    return [{"code": r["code"], "name": r["name"] or r["code"], "houses": [h for h in (r["houses"] or []) if h]} for r in rows]


# Visa group shown in charts: Q1/Q2/X1/X2/S2 keep 2 letters, others the first letter (L15, L30 -> L).
_VISA_GROUP = (
    "CASE WHEN UPPER(vr.visa_type) ~ '^(Q1|Q2|X1|X2|S2)' THEN UPPER(SUBSTRING(vr.visa_type FROM 1 FOR 2)) "
    "WHEN vr.visa_type = '' THEN '' ELSE UPPER(SUBSTRING(vr.visa_type FROM 1 FOR 1)) END"
)
IN_PROGRESS = ("submitted", "pending_review", "under_review", "needs_fix")


def _merge_houses(rows: list[dict[str, Any]], extra: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Rows grouped by (key, house) -> one row per key with totals and `houses` {house: n}."""
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        key = r["key"].isoformat() if isinstance(r["key"], date) else ("" if r["key"] is None else str(r["key"]))
        row = out.setdefault(key, {"key": key, "n": 0, **{k: 0 for k in extra}, "houses": {}})
        n = int(r["n"])
        row["n"] += n
        for k in extra:
            row[k] += int(r.get(k) or 0)
        house = str(r.get("house") or "")
        row["houses"][house] = row["houses"].get(house, 0) + n
    return list(out.values())


def chart_summary(filters: dict[str, Any]) -> dict[str, Any]:
    """Everything the chart page needs for one filter set; every series is split by house."""
    where, params = build_filters(filters)
    base = f"FROM visa_registrations vr LEFT JOIN agencies a ON a.id = vr.agency_id {where}"

    def grouped(expr: str, by_key: bool = False) -> list[dict[str, Any]]:
        rows = _fetch_all(
            f"""SELECT {expr} AS key,
                       vr.house AS house,
                       COUNT(*) AS n,
                       COUNT(*) FILTER (WHERE vr.status = ANY(%s)) AS approved,
                       COUNT(*) FILTER (WHERE vr.status = ANY(%s)) AS rejected
                {base} GROUP BY 1, 2""",
            [list(APPROVED), list(REJECTED), *params],
        )
        merged = _merge_houses(rows, ("approved", "rejected"))
        merged.sort(key=(lambda r: r["key"]) if by_key else (lambda r: (-r["n"], r["key"])))
        return merged

    by_day = _fetch_all(
        f"SELECT (vr.created_at AT TIME ZONE %s)::date AS key, vr.house AS house, COUNT(*) AS n {base} GROUP BY 1, 2",
        [_tz(), *params],
    )
    by_status = grouped("vr.status")
    total = sum(r["n"] for r in by_status)
    count = {r["key"]: r["n"] for r in by_status}
    approved = sum(count.get(s, 0) for s in APPROVED)
    rejected = sum(count.get(s, 0) for s in REJECTED)
    by_house = grouped("vr.house", by_key=True)
    return {
        "totals": {
            "total": total,
            "approved": approved,
            "rejected": rejected,
            "draft": sum(count.get(s, 0) for s in DRAFT),
            "in_progress": sum(count.get(s, 0) for s in IN_PROGRESS),
            "vip": int(_fetch_all(f"SELECT COUNT(*) AS n {base} AND vr.is_vip", params)[0]["n"]),
        },
        "houses": [r["key"] for r in by_house],
        "by_day": sorted(_merge_houses(by_day), key=lambda r: r["key"]),
        "by_status": by_status,
        "by_agency": grouped(f"COALESCE(a.code, '{UNKNOWN_AGENCY}')"),
        "by_visa": grouped(_VISA_GROUP),
        "by_staff": grouped(f"COALESCE(NULLIF(vr.staff_code, ''), '{UNKNOWN_STAFF}')"),
        "by_house": by_house,
    }


# ---------- profit estimate (ADMIN only) ----------
# Price of one record, in thousand VND ("k": 1k = 1,000 VND), by the month the
# record was first created (Vietnam time). Every record counts (drafts too).
# Before PROFIT_NEW_PRICE_FROM: one price for every house; from that day:
# cost 15k, revenue 25k for house HAI and 30k for the others.
PROFIT_NEW_PRICE_FROM = date(2026, 11, 1)
PROFIT_OLD_PRICE = {"revenue": 20, "cost": 14}
PROFIT_NEW_COST = 15
PROFIT_NEW_REVENUE_BY_HOUSE = {"HAI": 25}
PROFIT_NEW_REVENUE_DEFAULT = 30
# Records made by ADMIN (staff_code): cost 7k lower, so 7k more profit (any month).
PROFIT_ADMIN_STAFF = "ADMIN"
PROFIT_ADMIN_SAVING = 7


def profit_price(month: date, house: str, by_admin: bool = False) -> dict[str, int]:
    """Revenue and cost (k) of one record created in ``month`` (any day of it) by
    ``house``; ``by_admin``: made by ADMIN (cost PROFIT_ADMIN_SAVING lower)."""
    if month < PROFIT_NEW_PRICE_FROM:
        price = dict(PROFIT_OLD_PRICE)
    else:
        revenue = PROFIT_NEW_REVENUE_BY_HOUSE.get(str(house or "").upper(), PROFIT_NEW_REVENUE_DEFAULT)
        price = {"revenue": revenue, "cost": PROFIT_NEW_COST}
    if by_admin:
        price["cost"] -= PROFIT_ADMIN_SAVING
    return price


def profit_summary(filters: dict[str, Any]) -> dict[str, Any]:
    """Records per (month, house, made by ADMIN or not) with revenue, cost and
    profit (k); every record counts."""
    where, params = build_filters({k: filters.get(k) for k in ("date_from", "date_to", "house")})
    rows = _fetch_all(
        f"""SELECT date_trunc('month', vr.created_at AT TIME ZONE %s)::date AS month,
                   vr.house AS house, (UPPER(vr.staff_code) = %s) AS by_admin, COUNT(*) AS n
            FROM visa_registrations vr {where}
            GROUP BY 1, 2, 3 ORDER BY 1 DESC, 2, 3""",
        [_tz(), PROFIT_ADMIN_STAFF, *params],
    )
    out, total = [], {"n": 0, "revenue": 0, "cost": 0, "profit": 0}
    for r in rows:
        n = int(r["n"])
        by_admin = bool(r.get("by_admin"))
        price = profit_price(r["month"], r["house"], by_admin)
        row = {
            "month": r["month"].strftime("%Y-%m"),
            "house": r["house"] or "",
            "by_admin": by_admin,
            "n": n,
            "price_revenue": price["revenue"],
            "price_cost": price["cost"],
            "price_profit": price["revenue"] - price["cost"],
            "revenue": n * price["revenue"],
            "cost": n * price["cost"],
        }
        row["profit"] = row["revenue"] - row["cost"]
        for k in total:
            total[k] += row[k]
        out.append(row)
    return {
        "rows": out,
        "totals": total,
        "rules": {
            "new_from": PROFIT_NEW_PRICE_FROM.isoformat(),
            "old": PROFIT_OLD_PRICE,
            "new_cost": PROFIT_NEW_COST,
            "new_revenue_by_house": PROFIT_NEW_REVENUE_BY_HOUSE,
            "new_revenue_default": PROFIT_NEW_REVENUE_DEFAULT,
            "admin_saving": PROFIT_ADMIN_SAVING,
        },
    }


# ---------- records the sync of a house cannot find on the visa site ("api need new token") ----------
# The account of that house does not see them: in practice records tagged with the wrong house.

def own_record_ids(ids: list[int], staff: str) -> set[int]:
    """The ids among these whose record belongs to ``staff``."""
    if not ids or not staff:
        return set()
    rows = _fetch_all("SELECT id FROM visa_registrations WHERE id = ANY(%s) AND staff_code = %s", [list(ids), staff])
    return {int(r["id"]) for r in rows}


def list_records_by_ids(ids: list[int], house: str) -> list[dict[str, Any]]:
    """Records of these ids that are still tagged with `house`, plus the other houses where the
    same passport has a record (other_houses)."""
    if not ids:
        return []
    sql = """
        SELECT vr.id, vr.created_at, vr.house, vr.staff_code, vr.full_name, vr.passport_number,
               vr.visa_type, vr.status, vr.application_code, vr.first_applyid,
               COALESCE((SELECT string_agg(DISTINCT o.house, ',') FROM visa_registrations o
                         WHERE o.passport_number = vr.passport_number AND o.house <> vr.house
                           AND COALESCE(vr.passport_number, '') <> ''), '')
                   AS other_houses
        FROM visa_registrations vr
        WHERE vr.id = ANY(%s) AND vr.house = %s
        ORDER BY vr.created_at DESC, vr.id DESC
    """
    rows = _fetch_all(sql, [list(ids), str(house).upper()])
    for row in rows:
        row["created_at"] = row["created_at"].isoformat() if row.get("created_at") else ""
    return rows


def ids_in_other_house(ids: list[int], house: str) -> set[int]:
    """The ids among these (tagged with `house`) whose passport also has a record in another
    house: the not-found records that can be deleted (see delete_records_by_ids)."""
    if not ids:
        return set()
    sql = """
        SELECT vr.id FROM visa_registrations vr
        WHERE vr.id = ANY(%s) AND vr.house = %s AND COALESCE(vr.passport_number, '') <> ''
          AND EXISTS (SELECT 1 FROM visa_registrations o
                      WHERE o.passport_number = vr.passport_number AND o.house <> vr.house)
    """
    return {int(r["id"]) for r in _fetch_all(sql, [list(ids), str(house).upper()])}


def delete_records_by_ids(ids: list[int], house: str) -> list[dict[str, Any]]:
    """Delete these records (only those still tagged with `house`, and only when the same passport
    already has a record in another house: the copy that is kept); returns the deleted rows, whole."""
    if not ids:
        return []
    sql = """
        DELETE FROM visa_registrations vr
        WHERE vr.id = ANY(%s) AND vr.house = %s
          AND COALESCE(vr.passport_number, '') <> ''
          AND EXISTS (SELECT 1 FROM visa_registrations o
                      WHERE o.passport_number = vr.passport_number AND o.house <> vr.house)
        RETURNING vr.*
    """
    return _fetch_all(sql, [list(ids), str(house).upper()])
