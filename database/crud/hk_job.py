"""HK classify jobs (docs/hk_spec.md HK-F3): one row per folder sent from /web/hk to n8n.

draft_json   what the page sent: folder name, files [{name, bytes, kind}], customer form
uploaded_json names of the files already on R2 (under prefix)
steps_json   progress lines posted by n8n [{step, message, at}]
result_json  what n8n read: {files: [{name, kind, by, confidence, data, error}], ...}
"""
from __future__ import annotations

from typing import Any

from psycopg2.extras import Json, RealDictCursor

from database.connection import get_connection

_JSON = ("draft_json", "uploaded_json", "steps_json", "result_json")
_TEXT = ("created_by", "house", "folder", "prefix", "status", "error")


def _row(row: dict | None) -> dict[str, Any] | None:
    if not row:
        return None
    row = dict(row)
    for k in ("created_at", "updated_at"):
        row[k] = row[k].isoformat() if row.get(k) else ""
    return row


def create_job(job_id: str, entry: dict[str, Any]) -> None:
    values = {c: str(entry.get(c) or "") for c in _TEXT}
    values["status"] = values["status"] or "uploading"
    values.update({c: Json(entry.get(c, [] if c in ("uploaded_json", "steps_json") else {})) for c in _JSON})
    cols = ["job_id", *_TEXT, *_JSON]
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"INSERT INTO hk_jobs ({', '.join(cols)}) VALUES ({', '.join('%(' + c + ')s' for c in cols)})",
                    {"job_id": job_id, **values},
                )
    finally:
        conn.close()


def get_job(job_id: str) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("SELECT * FROM hk_jobs WHERE job_id = %s", [job_id])
                return _row(cursor.fetchone())
    finally:
        conn.close()


def update_job(job_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
    """Set the given columns (text or JSON); returns the row."""
    fields = {k: (Json(v) if k in _JSON else str(v)) for k, v in changes.items() if k in _JSON or k in _TEXT}
    if fields:
        sets = ", ".join(f"{k} = %({k})s" for k in fields)
        conn = get_connection()
        try:
            with conn:
                with conn.cursor() as cursor:
                    cursor.execute(f"UPDATE hk_jobs SET {sets}, updated_at = NOW() WHERE job_id = %(job_id)s",
                                   {**fields, "job_id": job_id})
        finally:
            conn.close()
    return get_job(job_id)


def add_step(job_id: str, step: dict[str, Any]) -> None:
    """Append one progress line (atomic, n8n may post while the page reads)."""
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cursor:
                cursor.execute("UPDATE hk_jobs SET steps_json = steps_json || %s::jsonb, updated_at = NOW() WHERE job_id = %s",
                               [Json([step]), job_id])
    finally:
        conn.close()


def list_jobs(created_by: str = "", limit: int = 30) -> list[dict[str, Any]]:
    """Newest first, without the big JSON columns. created_by empty = everyone."""
    where, params = ("WHERE created_by = %s", [created_by]) if created_by else ("", [])
    conn = get_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(f"SELECT job_id, created_by, house, folder, status, error, created_at, updated_at FROM hk_jobs "
                               f"{where} ORDER BY created_at DESC LIMIT %s", [*params, max(1, min(int(limit), 200))])
                return [_row(r) for r in cursor.fetchall()]
    finally:
        conn.close()
