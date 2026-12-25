from __future__ import annotations

import logging
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
from fastapi import HTTPException
from psycopg.rows import dict_row

logger = logging.getLogger(__name__)
SCHEMA = Path(__file__).with_name("schema.sql")
_schema_lock = threading.Lock()
_schema_ready_for: str | None = None


def _ensure_schema(url: str, conn: psycopg.Connection) -> None:
    global _schema_ready_for
    if _schema_ready_for == url:
        return
    with _schema_lock:
        if _schema_ready_for == url:
            return
        with conn.transaction():
            # Two instances starting together must not create tables at once.
            conn.execute("select pg_advisory_xact_lock(72012026)")
            conn.execute(SCHEMA.read_text(encoding="utf-8"))
        _schema_ready_for = url


@contextmanager
def connect() -> Iterator[psycopg.Connection]:
    """Open one connection for one unit of work.

    The hosted database sleeps when idle and drops open connections, so a fresh
    connection per request is more reliable here than a long-lived pool.
    """
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise HTTPException(503, "Accounts and saved imports are not configured on the API.")
    try:
        with psycopg.connect(
            url, row_factory=dict_row, connect_timeout=15, prepare_threshold=None
        ) as conn:
            _ensure_schema(url, conn)
            yield conn
    except psycopg.OperationalError as exc:
        logger.exception("Database unavailable")
        raise HTTPException(503, "The database is temporarily unavailable. Please try again.") from exc
