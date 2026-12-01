"""Bell notices on /web. Two kinds:

1. "status": records in a status someone must act on (now: "Hồ sơ đợi sửa"). Counted once per
   (user, record, status); when a record leaves the status its "seen" row is dropped, so it is
   notified again if it comes back to that status later.
2. "change": a record's status changed (sync, any writer): one row of visa_status_changes,
   written by the DB trigger trg_visa_status_change (database/schema.sql). Counted once per
   change: the user's watermark (web_notice_state.last_change_id) says up to which change the
   bell was opened. Changes INTO a notice status are left out (kind 1 already shows them).

The red number = notices not opened yet; opening the bell marks the shown ones as seen.
Who sees what: ADMIN sees every house, other users the records of their staff_code.
"""

from __future__ import annotations

from typing import Any

from psycopg2.extras import RealDictCursor

from database.connection import get_connection

# Statuses that raise a notice. Add more here later (label in web/index.html STATUS_LABEL).
NOTICE_STATUSES = ("needs_fix",)
LIST_LIMIT = 100
CHANGE_DAYS = 7       # status changes shown / counted in the bell
CHANGE_KEEP_DAYS = 30  # visa_status_changes rows kept


def _scope(staff_code: str) -> tuple[str, list[Any]]:
    staff = str(staff_code or "").strip().upper()
    if staff == "ADMIN":
        return "", []
    return " AND vr.staff_code = %s", [staff]


def _iso(row: dict[str, Any], key: str) -> None:
    row[key] = row[key].isoformat() if row.get(key) else ""


def list_notices(username: str, staff_code: str) -> dict[str, Any]:
    """{"unread": n, "items": [...], "last_change_id": id}: unread first, newest first.
    items: kind "status" (id = record id) or "change" (change_id, before, after)."""
    scope, scope_params = _scope(staff_code)
    status_base = f"""
        FROM visa_registrations vr
        LEFT JOIN web_notice_seen s
               ON s.username = %s AND s.registration_id = vr.id AND s.status = vr.status
        WHERE vr.status = ANY(%s){scope}
    """
    status_params = [username, list(NOTICE_STATUSES), *scope_params]
    change_base = f"""
        FROM visa_status_changes c
        JOIN visa_registrations vr ON vr.id = c.registration_id
        WHERE c.changed_at >= NOW() - INTERVAL '{CHANGE_DAYS} days'
          AND NOT (c.after_status = ANY(%s)){scope}
    """
    change_params = [list(NOTICE_STATUSES), *scope_params]
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("SELECT last_change_id FROM web_notice_state WHERE username = %s", (username,))
                state = cursor.fetchone()
                mark = int(state["last_change_id"]) if state else 0

                cursor.execute(f"SELECT COUNT(*) AS n {status_base} AND s.username IS NULL", status_params)
                unread = int(cursor.fetchone()["n"])
                cursor.execute(f"SELECT COUNT(*) AS n {change_base} AND c.id > %s", [*change_params, mark])
                unread += int(cursor.fetchone()["n"])

                cursor.execute(
                    f"""
                    SELECT vr.id, vr.full_name, vr.passport_number, vr.visa_type, vr.house,
                           vr.staff_code, vr.status, vr.application_code, vr.updated_at AS at,
                           (s.username IS NULL) AS is_new
                    {status_base}
                    ORDER BY is_new DESC, vr.updated_at DESC
                    LIMIT %s
                    """,
                    [*status_params, LIST_LIMIT],
                )
                status_rows = [dict(r, kind="status") for r in cursor.fetchall()]
                cursor.execute(
                    f"""
                    SELECT c.id AS change_id, vr.id, vr.full_name, vr.passport_number, vr.visa_type,
                           vr.house, vr.staff_code, c.after_status AS status, c.before_status AS before,
                           vr.application_code, c.changed_at AS at, (c.id > %s) AS is_new
                    {change_base}
                    ORDER BY c.id DESC
                    LIMIT %s
                    """,
                    [mark, *change_params, LIST_LIMIT],
                )
                change_rows = [dict(r, kind="change") for r in cursor.fetchall()]
    finally:
        conn.close()
    rows = status_rows + change_rows
    rows.sort(key=lambda r: (not r["is_new"], -(r["at"].timestamp() if r.get("at") else 0)))
    for row in rows:
        _iso(row, "at")
    last_change_id = max([mark, *(r["change_id"] for r in change_rows)])
    return {"unread": unread, "items": rows[:LIST_LIMIT], "last_change_id": last_change_id}


def mark_seen(username: str, staff_code: str, ids: list[int], last_change_id: int = 0) -> int:
    """Mark these records (in their current notice status, within the user's scope) and the
    changes up to last_change_id as seen. Also drops this user's seen rows of records that left
    their status, and changes older than CHANGE_KEEP_DAYS. Returns records added."""
    ids = [int(i) for i in ids if str(i).strip().lstrip("-").isdigit()][:1000]
    try:
        last_change_id = max(0, int(last_change_id or 0))
    except (TypeError, ValueError):
        last_change_id = 0
    scope, scope_params = _scope(staff_code)
    added = 0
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
                cursor.execute(
                    f"DELETE FROM visa_status_changes WHERE changed_at < NOW() - INTERVAL '{CHANGE_KEEP_DAYS} days'"
                )
                if last_change_id:
                    cursor.execute(
                        """
                        INSERT INTO web_notice_state (username, last_change_id) VALUES (%s, %s)
                        ON CONFLICT (username) DO UPDATE
                            SET last_change_id = GREATEST(web_notice_state.last_change_id, EXCLUDED.last_change_id),
                                updated_at = NOW()
                        """,
                        (username, last_change_id),
                    )
                if ids:
                    cursor.execute(
                        f"""
                        INSERT INTO web_notice_seen (username, registration_id, status)
                        SELECT %s, vr.id, vr.status FROM visa_registrations vr
                        WHERE vr.id = ANY(%s) AND vr.status = ANY(%s){scope}
                        ON CONFLICT DO NOTHING
                        """,
                        [username, ids, list(NOTICE_STATUSES), *scope_params],
                    )
                    added = cursor.rowcount
    finally:
        conn.close()
    return added
