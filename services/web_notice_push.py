"""Push for the /web bell: no polling from the page.

The DB trigger trg_web_notice_status (database/schema.sql) sends NOTIFY web_notice when a
record's status changes (sync, /run, any writer, from any house instance). One thread here
LISTENs (started with the first open page) and wakes every open page's stream; the page
then reloads /web/notices once.
"""

from __future__ import annotations

import asyncio
import select
import threading
import time

from database.connection import get_connection

CHANNEL = "web_notice"
DEBOUNCE_SECONDS = 2.0  # a sync updates many rows: one wake-up for the whole batch
RETRY_SECONDS = 10.0

_lock = threading.Lock()
_subscribers: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()
_thread: threading.Thread | None = None


def subscribe() -> asyncio.Queue:
    queue: asyncio.Queue = asyncio.Queue(maxsize=1)
    with _lock:
        _subscribers.add((asyncio.get_running_loop(), queue))
    _ensure_thread()
    return queue


def unsubscribe(queue: asyncio.Queue) -> None:
    with _lock:
        for item in [s for s in _subscribers if s[1] is queue]:
            _subscribers.discard(item)


def _put(queue: asyncio.Queue) -> None:
    if queue.empty():  # one pending wake-up is enough
        queue.put_nowait("changed")


def wake_all() -> None:
    with _lock:
        subs = list(_subscribers)
    for loop, queue in subs:
        try:
            loop.call_soon_threadsafe(_put, queue)
        except RuntimeError:  # loop closed
            unsubscribe(queue)


def _ensure_thread() -> None:
    global _thread
    with _lock:
        if _thread and _thread.is_alive():
            return
        _thread = threading.Thread(target=_listen_forever, name="web-notice-listen", daemon=True)
        _thread.start()


def _listen_forever() -> None:
    while True:
        conn = None
        try:
            conn = get_connection()
            conn.autocommit = True
            with conn.cursor() as cursor:
                cursor.execute(f"LISTEN {CHANNEL}")
            wake_all()  # reconnected: something may have changed meanwhile
            while True:
                if select.select([conn], [], [], 60)[0] == []:
                    continue
                conn.poll()
                if not conn.notifies:
                    continue
                time.sleep(DEBOUNCE_SECONDS)
                conn.poll()
                conn.notifies.clear()
                wake_all()
        except Exception:
            time.sleep(RETRY_SECONDS)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
