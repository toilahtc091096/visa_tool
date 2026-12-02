"""Nhắc việc of /web (panel next to the bell), one list per web user.

Ticked = done_at set: shown struck through for the rest of that day, deleted from the next
day on (Vietnam time, checked whenever the list is read). Not ticked = kept until deleted.
"""

from __future__ import annotations

from typing import Any

from psycopg2.extras import RealDictCursor

from database.connection import get_connection

MAX_TEXT = 500
MAX_ITEMS = 200
_TZ = "Asia/Ho_Chi_Minh"
_PURGE = f"""
    DELETE FROM web_todos
    WHERE username = %s AND done_at IS NOT NULL
      AND (done_at AT TIME ZONE '{_TZ}')::date < (NOW() AT TIME ZONE '{_TZ}')::date
"""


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
        "text": row["text"],
        "done": row["done_at"] is not None,
        "created_at": row["created_at"].isoformat() if row.get("created_at") else "",
    }


def list_todos(username: str) -> list[dict[str, Any]]:
    """The user's reminders: not done first (oldest first), then today's done ones."""
    _run(_PURGE, (username,))
    rows = _run(
        "SELECT id, text, done_at, created_at FROM web_todos WHERE username = %s "
        "ORDER BY (done_at IS NOT NULL), created_at, id LIMIT %s",
        (username, MAX_ITEMS), "all",
    )
    return [_row(r) for r in rows]


def add_todo(username: str, text: str) -> dict[str, Any]:
    text = str(text or "").strip()[:MAX_TEXT]
    if not text:
        raise ValueError("Nội dung nhắc việc trống")
    row = _run(
        "INSERT INTO web_todos (username, text) VALUES (%s, %s) RETURNING id, text, done_at, created_at",
        (username, text), "one",
    )
    return _row(row)


def set_done(username: str, todo_id: int, done: bool) -> bool:
    return _run(
        "UPDATE web_todos SET done_at = CASE WHEN %s THEN COALESCE(done_at, NOW()) END "
        "WHERE id = %s AND username = %s",
        (bool(done), int(todo_id), username),
    ) > 0


def delete_todo(username: str, todo_id: int) -> bool:
    return _run("DELETE FROM web_todos WHERE id = %s AND username = %s", (int(todo_id), username)) > 0
