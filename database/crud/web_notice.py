"""Bell notices on /web: records in a status someone must act on (now: "Hồ sơ đợi sửa").

A record counts once per (user, record, status): the red number shows the records the
user has not opened the bell for yet. Opening the bell marks the shown ones as seen.
When a record leaves the status its "seen" row is dropped, so it is notified again
if it comes back to that status later.

Who sees what: ADMIN sees every house, other users the records of their staff_code.
"""

from __future__ import annotations

from typing import Any

from psycopg2.extras import RealDictCursor

from database.connection import get_connection

# Statuses that raise a notice. Add more here later (label in web/index.html STATUS_LABEL).
NOTICE_STATUSES = ("needs_fix",)
LIST_LIMIT = 100


def _scope(staff_code: str) -> tuple[str, list[Any]]:
    staff = str(staff_code or "").strip().upper()
    if staff == "ADMIN":
        return "", []
    return " AND vr.staff_code = %s", [staff]


def list_notices(username: str, staff_code: str) -> dict[str, Any]:
    """{"unread": n, "items": [...]}: newest unread first, then the seen ones."""
    scope, scope_params = _scope(staff_code)
    base = f"""
        FROM visa_registrations vr
        LEFT JOIN web_notice_seen s
               ON s.username = %s AND s.registration_id = vr.id AND s.status = vr.status
        WHERE vr.status = ANY(%s){scope}
    """
    params = [username, list(NOTICE_STATUSES), *scope_params]
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(f"SELECT COUNT(*) AS n {base} AND s.username IS NULL", params)
                unread = int(cursor.fetchone()["n"])
                cursor.execute(
                    f"""
                    SELECT vr.id, vr.full_name, vr.passport_number, vr.visa_type, vr.house,
                           vr.staff_code, vr.status, vr.application_code, vr.updated_at,
                           (s.username IS NULL) AS is_new
                    {base}
                    ORDER BY is_new DESC, vr.updated_at DESC
                    LIMIT %s
                    """,
                    [*params, LIST_LIMIT],
                )
                rows = [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()
    for row in rows:
        row["updated_at"] = row["updated_at"].isoformat() if row.get("updated_at") else ""
    return {"unread": unread, "items": rows}


def mark_seen(username: str, staff_code: str, ids: list[int]) -> int:
    """Mark these records (in their current notice status, within the user's scope) as seen.
    Also drops this user's seen rows of records that left that status. Returns rows added."""
    ids = [int(i) for i in ids if str(i).strip().lstrip("-").isdigit()][:1000]
    scope, scope_params = _scope(staff_code)
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    DELETE FROM web_notice_seen s
                    WHERE s.username = %s
                      AND NOT EXISTS (SELECT 1 FROM visa_registrations vr
                                      WHERE vr.id = s.registration_id AND vr.status = s.status)
                    """,
                    (username,),
                )
                if not ids:
                    return 0
                cursor.execute(
                    f"""
                    INSERT INTO web_notice_seen (username, registration_id, status)
                    SELECT %s, vr.id, vr.status FROM visa_registrations vr
                    WHERE vr.id = ANY(%s) AND vr.status = ANY(%s){scope}
                    ON CONFLICT DO NOTHING
                    """,
                    [username, ids, list(NOTICE_STATUSES), *scope_params],
                )
                return cursor.rowcount
    finally:
        conn.close()
