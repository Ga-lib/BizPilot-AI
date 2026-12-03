from __future__ import annotations

import io
import os
from uuid import UUID, uuid4

import httpx
import pandas as pd
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.services.analytics import analyze_frame, demo_frame

app = FastAPI(
    title="BizPilot AI API",
    version="0.2.0",
    description="Evidence-first, tenant-scoped business analytics API.",
)
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
IMPORT_BUCKET = "bizpilot-imports"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def _require_supabase() -> None:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise HTTPException(503, "Persistent imports are not configured on the API.")


def _auth_headers(token: str) -> dict[str, str]:
    _require_supabase()
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


async def _request_user(token: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                f"{SUPABASE_URL}/auth/v1/user",
                headers=_auth_headers(token),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Could not verify the Supabase session.") from exc
    if response.status_code != 200:
        raise HTTPException(401, "Your session is invalid or expired. Please sign in again.")
    return response.json()


async def _require_org_admin(token: str, organization_id: UUID) -> dict:
    user = await _request_user(token)
    params = {
        "select": "role",
        "organization_id": f"eq.{organization_id}",
        "user_id": f"eq.{user['id']}",
        "limit": "1",
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                f"{SUPABASE_URL}/rest/v1/organization_members",
                params=params,
                headers=_auth_headers(token),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Could not verify workspace membership.") from exc
    if response.status_code != 200:
        raise HTTPException(403, "Could not verify access to this workspace.")
    memberships = response.json()
    if not memberships or memberships[0].get("role") not in {"owner", "admin"}:
        raise HTTPException(403, "Only workspace owners and admins can import datasets.")
    return user


def _supabase_error(response: httpx.Response, fallback: str) -> HTTPException:
    try:
        detail = response.json().get("message") or response.json().get("hint") or fallback
    except Exception:
        detail = fallback
    return HTTPException(response.status_code if response.status_code < 500 else 502, detail)


@app.get("/health")
def health():
    return {"status": "ok", "service": "bizpilot-api", "version": "0.2.0"}


@app.get("/api/v1/analytics/demo")
def demo_analytics():
    return {"source": "built-in illustrative demo dataset", **analyze_frame(demo_frame())}


@app.post("/api/v1/analytics/csv")
async def analyze_csv(
    file: UploadFile = File(...),
    organization_id: UUID | None = Form(default=None),
    authorization: str | None = Header(default=None),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(415, "Upload a .csv file.")
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "CSV must be 10 MB or smaller.")
    try:
        frame = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(400, "Could not parse CSV. Check its encoding and delimiter.") from exc
    if frame.empty:
        raise HTTPException(400, "The CSV has no data rows.")
    if len(frame.columns) > 100:
        raise HTTPException(400, "CSV exceeds the 100-column limit.")

    analysis = analyze_frame(frame)
    if organization_id is None:
        # Local development remains usable without persistence.
        return {"source": file.filename, **analysis}
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in before importing a dataset.")
    token = authorization.split(" ", 1)[1].strip()
    user = await _require_org_admin(token, organization_id)

    import_id = uuid4()
    storage_path = f"{organization_id}/{import_id}.csv"
    headers = _auth_headers(token)
    headers["Content-Type"] = "text/csv"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            stored = await client.post(
                f"{SUPABASE_URL}/storage/v1/object/{IMPORT_BUCKET}/{storage_path}",
                content=raw,
                headers=headers,
            )
            if stored.status_code not in (200, 201):
                raise _supabase_error(stored, "Could not store the CSV file.")
            metadata = {
                "id": str(import_id),
                "organization_id": str(organization_id),
                "created_by": user["id"],
                "filename": file.filename[:255],
                "storage_path": storage_path,
                "file_size_bytes": len(raw),
                "row_count": analysis["row_count"],
                "columns": analysis["columns"],
                "metrics": analysis["metrics"],
                "monthly_revenue": analysis["monthly_revenue"],
            }
            saved = await client.post(
                f"{SUPABASE_URL}/rest/v1/data_imports",
                json=metadata,
                headers={**_auth_headers(token), "Prefer": "return=representation"},
            )
            if saved.status_code not in (200, 201):
                await client.delete(
                    f"{SUPABASE_URL}/storage/v1/object/{IMPORT_BUCKET}/{storage_path}",
                    headers=_auth_headers(token),
                )
                raise _supabase_error(saved, "The file was stored but its import record could not be saved.")
    except httpx.HTTPError as exc:
        raise HTTPException(503, "The persistent import service is temporarily unavailable.") from exc

    return {
        "id": str(import_id),
        "source": file.filename,
        "organization_id": str(organization_id),
        "created_at": saved.json()[0].get("created_at") if saved.json() else None,
        **analysis,
        "persisted": True,
    }


@app.get("/api/v1/analytics/imports/latest")
async def latest_import(
    organization_id: UUID,
    authorization: str | None = Header(default=None),
):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in to access saved imports.")
    token = authorization.split(" ", 1)[1].strip()
    await _request_user(token)
    params = {
        "select": "id,filename,storage_path,created_at",
        "organization_id": f"eq.{organization_id}",
        "order": "created_at.desc",
        "limit": "1",
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                f"{SUPABASE_URL}/rest/v1/data_imports",
                params=params,
                headers=_auth_headers(token),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Could not load saved imports.") from exc
    if response.status_code != 200:
        raise _supabase_error(response, "Could not load saved imports.")
    records = response.json()
    if not records:
        raise HTTPException(404, "No saved CSV imports exist for this workspace yet.")
    record = records[0]
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            stored = await client.get(
                f"{SUPABASE_URL}/storage/v1/object/{IMPORT_BUCKET}/{record['storage_path']}",
                headers=_auth_headers(token),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Could not retrieve the saved CSV file.") from exc
    if stored.status_code != 200:
        raise _supabase_error(stored, "Could not retrieve the saved CSV file.")
    try:
        frame = pd.read_csv(io.BytesIO(stored.content))
    except Exception as exc:
        raise HTTPException(422, "The saved CSV could not be parsed for analysis.") from exc
    analysis = analyze_frame(frame)
    return {
        "id": record["id"],
        "source": record["filename"],
        "created_at": record["created_at"],
        **analysis,
        "persisted": True,
    }


@app.get("/")
def root():
    return {"name": "BizPilot AI", "docs": "/docs", "health": "/health"}
