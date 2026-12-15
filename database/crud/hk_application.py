"""Hong Kong applications saved on ImmD by POST /run-hk (docs/hk_spec.md 9.3).

One row per real run: status "saved" with the refNo (valid 14 days on ImmD, the customer
gets it by email) or "error" with the step that failed. payload_json is the case JSON
(file names only, never file bytes / base64).
"""

from __future__ import annotations

from typing import Any

from psycopg2.extras import Json, RealDictCursor

from database.connection import get_connection

LIST_LIMIT = 300
_COLUMNS = ("job_id", "house", "created_by", "passport_no", "full_name", "email", "dob", "passport_expiry",
            "trn", "ern", "ref_no", "save_expired_at", "status", "error")


def add_application(entry: dict[str, Any]) -> int:
    """Insert one run. Returns the new row id."""
    row = {c: str(entry.get(c) or "") for c in _COLUMNS}
    row["passport_no"] = row["passport_no"].upper()
    row["house"] = row["house"].upper()
    row["status"] = row["status"] or "saved"
    row["error"] = row["error"][:2000]
    row["payload_json"] = Json(entry.get("payload_json") or {})
    cols = list(_COLUMNS) + ["payload_json"]
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    f"INSERT INTO hk_applications ({', '.join(cols)}) "
                    f"VALUES ({', '.join('%(' + c + ')s' for c in cols)}) RETURNING id",
                    row,
                )
                return int(cursor.fetchone()["id"])
    finally:
        conn.close()


def list_applications(q: str = "", limit: int = LIST_LIMIT) -> list[dict[str, Any]]:
    """Newest first, without payload_json. q: part of passport, name, ref_no, email or user."""
    where, params = "", []
    text = str(q or "").strip()
    if text:
        like = "%" + text.replace("%", "").replace("_", "") + "%"
        where = ("WHERE passport_no ILIKE %s OR full_name ILIKE %s OR ref_no ILIKE %s "
                 "OR email ILIKE %s OR created_by ILIKE %s")
        params = [like] * 5
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    f"SELECT id, {', '.join(_COLUMNS)}, created_at FROM hk_applications {where} "
                    "ORDER BY created_at DESC, id DESC LIMIT %s",
                    [*params, max(1, min(int(limit), 1000))],
                )
                rows = [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()
    for row in rows:
        row["created_at"] = row["created_at"].isoformat() if row.get("created_at") else ""
    return rows


def get_application(app_id: int) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("SELECT * FROM hk_applications WHERE id = %s", [int(app_id)])
                row = cursor.fetchone()
    finally:
        conn.close()
    if not row:
        return None
    row = dict(row)
    for k in ("created_at", "updated_at"):
        row[k] = row[k].isoformat() if row.get(k) else ""
    return row


EDITABLE_STATUSES = ("saved", "submitted", "error")


def update_application(app_id: int, changes: dict[str, Any]) -> dict[str, Any] | None:
    """Staff edits from /web/hk: ref_no (new code after another Save and Exit on ImmD),
    save_expired_at, status. Other keys are ignored. Returns the row, or None if it does not exist."""
    fields = {k: str(changes[k]).strip() for k in ("ref_no", "save_expired_at", "status") if k in changes}
    if "status" in fields and fields["status"] not in EDITABLE_STATUSES:
        raise ValueError(f"status phải là một trong {', '.join(EDITABLE_STATUSES)}")
    if fields:
        sets = ", ".join(f"{k} = %({k})s" for k in fields)
        conn = get_connection()
        try:
            with conn:
                with conn.cursor() as cursor:
                    cursor.execute(f"UPDATE hk_applications SET {sets}, updated_at = NOW() WHERE id = %(id)s",
                                   {**fields, "id": int(app_id)})
        finally:
            conn.close()
    return get_application(app_id)
