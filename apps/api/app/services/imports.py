"""Saved CSV files. Reads join on membership, so other workspaces look empty."""
from __future__ import annotations

import gzip
from uuid import UUID, uuid4

from fastapi import HTTPException

from app.db.connection import connect

# Only the latest import is ever shown; a few older ones are kept as a safety net.
IMPORTS_KEPT_PER_WORKSPACE = 3


def save(organization_id: UUID, user_id: UUID, filename: str, raw: bytes, row_count: int) -> dict:
    with connect() as conn:
        saved = conn.execute(
            "insert into data_imports"
            " (id, organization_id, created_by, filename, file_size_bytes, row_count, content_gzip)"
            " values (%s, %s, %s, %s, %s, %s, %s) returning id, created_at",
            (uuid4(), organization_id, user_id, filename[:255], len(raw), row_count, gzip.compress(raw)),
        ).fetchone()
        conn.execute(
            "delete from data_imports where organization_id = %s and id not in ("
            " select id from data_imports where organization_id = %s"
            " order by created_at desc limit %s)",
            (organization_id, organization_id, IMPORTS_KEPT_PER_WORKSPACE),
        )
    return saved


def latest(organization_id: UUID, user_id: UUID) -> tuple[dict, bytes]:
    with connect() as conn:
        row = conn.execute(
            "select i.id, i.filename, i.created_at, i.content_gzip from data_imports i"
            " join organization_members m on m.organization_id = i.organization_id"
            " where i.organization_id = %s and m.user_id = %s"
            " order by i.created_at desc limit 1",
            (organization_id, user_id),
        ).fetchone()
    if not row:
        raise HTTPException(404, "No saved CSV imports exist for this workspace yet.")
    raw = gzip.decompress(row.pop("content_gzip"))
    return row, raw
