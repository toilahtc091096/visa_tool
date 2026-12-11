"""Gắn sao (tab Quản trị of /web): each web user stars records for themselves.

Stars are personal: a user sees and changes only their own. Anyone may star; a staff account
only the records it may see (its staff_code), ADMIN any record.

A star remembers up to which visa_status_changes.id its popup was seen (last_change_id). When
starring it is the newest change, so only the changes after starring pop up. The popup lists
every change of the user's starred records newer than that; "Đã xem" moves it forward.
visa_status_changes is written by the DB trigger trg_visa_status_change (database/schema.sql).
"""

from __future__ import annotations

from typing import Any

from psycopg2.extras import RealDictCursor

from database.connection import get_connection

LIST_LIMIT = 200


def _run(sql: str, params: list[Any], fetch: str = "") -> Any:
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(sql, params)
                if fetch == "one":
                    return cursor.fetchone()
                if fetch == "all":
                    return cursor.fetchall()
                return cursor.rowcount
    finally:
        conn.close()


def set_star(username: str, staff_code: str, registration_id: int, on: bool) -> bool:
    """Star / unstar a record for this user. False = no such record in the user's scope."""
    staff = str(staff_code or "").strip().upper()
    if not on:
        _run("DELETE FROM web_stars WHERE username = %s AND registration_id = %s",
             [username, int(registration_id)])
        return True
    scope, params = ("", []) if staff == "ADMIN" else (" AND vr.staff_code = %s", [staff])
    added = _run(
        f"""
        INSERT INTO web_stars (username, registration_id, last_change_id)
        SELECT %s, vr.id, COALESCE((SELECT MAX(id) FROM visa_status_changes), 0)
        FROM visa_registrations vr
        WHERE vr.id = %s{scope}
        ON CONFLICT (username, registration_id) DO NOTHING
        """,
        [username, int(registration_id), *params],
    )
    if added:
        return True
    # already starred (conflict) or not in scope
    return bool(_run("SELECT 1 FROM web_stars WHERE username = %s AND registration_id = %s",
                     [username, int(registration_id)], "one"))


def list_changes(username: str) -> dict[str, Any]:
    """{"items": [...], "last_change_id": id}: status changes of the user's starred records not
    seen yet, newest first. Item: change_id, id, house, passport_number, full_name, visa_type,
    application_code, before, status (after), at."""
    rows = _run(
        """
        SELECT c.id AS change_id, vr.id, vr.house, vr.passport_number, vr.full_name, vr.visa_type,
               vr.application_code, c.before_status AS before, c.after_status AS status,
               c.changed_at AS at
        FROM web_stars s
        JOIN visa_status_changes c ON c.registration_id = s.registration_id AND c.id > s.last_change_id
        JOIN visa_registrations vr ON vr.id = s.registration_id
        WHERE s.username = %s
        ORDER BY c.id DESC
        LIMIT %s
        """,
        [username, LIST_LIMIT],
        "all",
    )
    items = []
    for row in rows:
        row = dict(row)
        row["at"] = row["at"].isoformat() if row.get("at") else ""
        items.append(row)
    return {"items": items, "last_change_id": max([0, *(r["change_id"] for r in items)])}


def mark_seen(username: str, last_change_id: int) -> int:
    """The popup was seen up to this change: it is not shown again. Changes that came after
    it stay. Also drops this user's stars of records that no longer exist. Returns stars moved."""
    try:
        last_change_id = max(0, int(last_change_id or 0))
    except (TypeError, ValueError):
        last_change_id = 0
    _run(
        """
        DELETE FROM web_stars s WHERE s.username = %s
          AND NOT EXISTS (SELECT 1 FROM visa_registrations vr WHERE vr.id = s.registration_id)
        """,
        [username],
    )
    if not last_change_id:
        return 0
    return _run(
        "UPDATE web_stars SET last_change_id = %s WHERE username = %s AND last_change_id < %s",
        [last_change_id, username, last_change_id],
    )
