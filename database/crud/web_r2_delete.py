"""History of tab "Xoá thư mục R2" on /web: who deleted which folder of which house.

Only the KEEP newest deletions are kept per passport number; a deletion without one (folder
name not a passport number, none typed) is kept per house + folder. ADMIN reads the list.
"""

from __future__ import annotations

from typing import Any

from psycopg2.extras import RealDictCursor

from database.connection import get_connection

KEEP = 3
LIST_LIMIT = 300


def add_delete(entry: dict[str, Any]) -> int:
    """Save one deletion and drop the older ones of the same passport (or house + folder)
    beyond KEEP. Returns the new row id."""
    row = {
        "username": str(entry.get("username") or ""),
        "staff_code": str(entry.get("staff_code") or "").upper(),
        "house": str(entry.get("house") or "").upper(),
        "prefix": str(entry.get("prefix") or ""),
        "passport_number": str(entry.get("passport_number") or "").upper(),
        "files": int(entry.get("files") or 0),
        "bytes": int(entry.get("bytes") or 0),
    }
    if row["passport_number"]:
        same, same_params = "passport_number = %s", [row["passport_number"]]
    else:
        same, same_params = "passport_number = '' AND house = %s AND prefix = %s", [row["house"], row["prefix"]]
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    INSERT INTO web_r2_deletes (username, staff_code, house, prefix, passport_number, files, bytes)
                    VALUES (%(username)s, %(staff_code)s, %(house)s, %(prefix)s, %(passport_number)s, %(files)s, %(bytes)s)
                    RETURNING id
                    """,
                    row,
                )
                new_id = int(cursor.fetchone()["id"])
                cursor.execute(
                    f"""
                    DELETE FROM web_r2_deletes WHERE id IN (
                        SELECT id FROM (
                            SELECT id, ROW_NUMBER() OVER (ORDER BY deleted_at DESC, id DESC) AS rn
                            FROM web_r2_deletes WHERE {same}
                        ) t WHERE t.rn > %s
                    )
                    """,
                    [*same_params, KEEP],
                )
    finally:
        conn.close()
    return new_id


def list_deletes(q: str = "", limit: int = LIST_LIMIT) -> list[dict[str, Any]]:
    """Deletions, newest first. q: part of the passport number, folder or user name."""
    where, params = "", []
    text = str(q or "").strip()
    if text:
        like = "%" + text.replace("%", "").replace("_", "") + "%"
        where = "WHERE passport_number ILIKE %s OR prefix ILIKE %s OR username ILIKE %s OR staff_code ILIKE %s"
        params = [like, like, like, like]
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    f"""
                    SELECT id, username, staff_code, house, prefix, passport_number, files, bytes, deleted_at
                    FROM web_r2_deletes {where}
                    ORDER BY deleted_at DESC, id DESC
                    LIMIT %s
                    """,
                    [*params, max(1, min(int(limit), 1000))],
                )
                rows = [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()
    for row in rows:
        row["deleted_at"] = row["deleted_at"].isoformat() if row.get("deleted_at") else ""
    return rows
