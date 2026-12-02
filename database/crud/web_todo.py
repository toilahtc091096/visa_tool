"""Nhắc việc of /web (panel next to the bell), one list per web user.

Ticked = done_at set: shown struck through for the rest of that day, deleted from the next
day on (Vietnam time, checked whenever a list is read). Not ticked = kept until deleted.
ADMIN sees every user's list and can push a reminder to one user or to all (non-ADMIN)
users: the row belongs to that user, created_by = the admin.
"""

from __future__ import annotations

from typing import Any

from psycopg2.extras import RealDictCursor

from database.connection import get_connection

MAX_TEXT = 500
MAX_ITEMS = 200
MAX_ITEMS_ALL = 1000
_TZ = "Asia/Ho_Chi_Minh"
_EXPIRED = (f"done_at IS NOT NULL AND (done_at AT TIME ZONE '{_TZ}')::date "
            f"< (NOW() AT TIME ZONE '{_TZ}')::date")
_COLS = "t.id, t.username, t.text, t.done_at, t.created_at, t.created_by"


def _run(sql: str, params: tuple, fetch: str = "") -> Any:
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


def _row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "username": row["username"],
        "text": row["text"],
        "done": row["done_at"] is not None,
        "created_at": row["created_at"].isoformat() if row.get("created_at") else "",
        "created_by": row.get("created_by") or "",
    }


def list_todos(username: str | None) -> list[dict[str, Any]]:
    """Reminders of ``username`` (None = every user, for ADMIN): not done first, oldest first."""
    if username is None:
        _run(f"DELETE FROM web_todos WHERE {_EXPIRED}", ())
        rows = _run(
            f"SELECT {_COLS} FROM web_todos t "
            "ORDER BY (t.done_at IS NOT NULL), t.username, t.created_at, t.id LIMIT %s",
            (MAX_ITEMS_ALL,), "all",
        )
    else:
        _run(f"DELETE FROM web_todos WHERE username = %s AND {_EXPIRED}", (username,))
        rows = _run(
            f"SELECT {_COLS} FROM web_todos t WHERE t.username = %s "
            "ORDER BY (t.done_at IS NOT NULL), t.created_at, t.id LIMIT %s",
            (username, MAX_ITEMS), "all",
        )
    return [_row(r) for r in rows]


def push_targets() -> list[str]:
    """Usernames an ADMIN can push to: active web users that are not ADMIN."""
    rows = _run(
        "SELECT username FROM web_users WHERE active AND UPPER(staff_code) <> 'ADMIN' ORDER BY username",
        (), "all",
    )
    return [r["username"] for r in rows]


def add_todo(usernames: list[str], text: str, created_by: str = "") -> int:
    """One row per username (the same text). Returns how many were added."""
    text = str(text or "").strip()[:MAX_TEXT]
    if not text:
        raise ValueError("Nội dung nhắc việc trống")
    if not usernames:
        raise ValueError("Không có người nhận")
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cursor:
                for u in usernames:
                    cursor.execute(
                        "INSERT INTO web_todos (username, text, created_by) VALUES (%s, %s, %s)",
                        (u, text, created_by),
                    )
    finally:
        conn.close()
    return len(usernames)


def set_done(username: str | None, todo_id: int, done: bool) -> bool:
    """username None = any user's reminder (ADMIN)."""
    sql = "UPDATE web_todos SET done_at = CASE WHEN %s THEN COALESCE(done_at, NOW()) END WHERE id = %s"
    params: tuple = (bool(done), int(todo_id))
    if username is not None:
        sql += " AND username = %s"
        params += (username,)
    return _run(sql, params) > 0


def delete_todo(username: str | None, todo_id: int) -> bool:
    sql, params = "DELETE FROM web_todos WHERE id = %s", (int(todo_id),)
    if username is not None:
        sql += " AND username = %s"
        params += (username,)
    return _run(sql, params) > 0
