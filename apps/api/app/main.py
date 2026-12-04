from __future__ import annotations

import asyncio
import io
import os
import time
from datetime import datetime, timezone
from uuid import UUID, uuid4

import httpx
import pandas as pd
from fastapi import FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape as xml_escape

from app.services.analytics import analyze_frame, demo_frame, _find_column, _key, _numeric
from app.services.analyst import answer_question

app = FastAPI(
    title="BizPilot AI API",
    version="0.4.0",
    description="Evidence-first, tenant-scoped business analytics API.",
    # The app does not configure an OpenTelemetry log provider. Keep native
    # request logging disabled until a compatible provider is configured.
    telemetry={"logs": False},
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
ANONYMOUS_CSV_RATE_LIMIT = 5
ANONYMOUS_CSV_RATE_WINDOW_SECONDS = 60
_anon_csv_hits: dict[str, list[float]] = {}
_anon_csv_lock = asyncio.Lock()


async def _enforce_anonymous_csv_rate_limit(client_ip: str) -> None:
    """Apply a per-process rolling-window limit to non-persistent CSV analysis."""
    now = time.monotonic()
    async with _anon_csv_lock:
        recent = [
            hit for hit in _anon_csv_hits.get(client_ip, [])
            if now - hit < ANONYMOUS_CSV_RATE_WINDOW_SECONDS
        ]
        if len(recent) >= ANONYMOUS_CSV_RATE_LIMIT:
            retry_after = max(
                1,
                int(ANONYMOUS_CSV_RATE_WINDOW_SECONDS - (now - recent[0])) + 1,
            )
            _anon_csv_hits[client_ip] = recent
            raise HTTPException(
                429,
                "Too many anonymous CSV analyses. Please try again shortly.",
                headers={"Retry-After": str(retry_after)},
            )
        recent.append(now)
        _anon_csv_hits[client_ip] = recent

        # Keep abandoned client keys from growing without bound.
        if len(_anon_csv_hits) > 10_000:
            expired = [
                key for key, hits in _anon_csv_hits.items()
                if not hits or now - hits[-1] >= ANONYMOUS_CSV_RATE_WINDOW_SECONDS
            ]
            for key in expired:
                _anon_csv_hits.pop(key, None)


class AnalystRequest(BaseModel):
    organization_id: UUID
    question: str = Field(min_length=3, max_length=500)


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
        payload = response.json()
        detail = payload.get("message") or payload.get("hint") or fallback
    except Exception:
        detail = fallback
    return HTTPException(response.status_code if response.status_code < 500 else 502, detail)


async def _latest_saved_frame(token: str, organization_id: UUID) -> tuple[dict, pd.DataFrame]:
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
    if frame.empty:
        raise HTTPException(422, "The saved CSV contains no data rows.")
    return record, frame


def _token(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in to access saved imports.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(401, "Sign in to access saved imports.")
    return token


def _json_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _record_columns(frame: pd.DataFrame) -> dict:
    return {
        "company": _find_column(frame.columns, {"company_name", "company", "customer_name", "account_name", "customer", "client_name"}),
        "industry": _find_column(frame.columns, {"industry", "sector", "business_type"}),
        "region": _find_column(frame.columns, {"region", "country", "market", "territory", "location"}),
        "status": _find_column(frame.columns, {"account_status", "status", "customer_status", "subscription_status"}),
        "revenue": _find_column(frame.columns, {"revenue", "sales", "amount", "mrr", "arr", "annual_revenue", "annual_revenue_usd", "yearly_revenue", "total_revenue", "revenue_usd", "sales_amount", "deal_value", "contract_value"}),
        "employees": _find_column(frame.columns, {"employees", "employee_count", "staff_count", "number_of_employees"}),
        "last_order": _find_column(frame.columns, {"last_order_date", "last_purchase_date", "last_activity_date"}),
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "bizpilot-api", "version": "0.4.0"}


@app.get("/api/v1/analytics/demo")
def demo_analytics():
    return {"source": "built-in illustrative demo dataset", **analyze_frame(demo_frame())}


@app.post("/api/v1/analytics/csv")
async def analyze_csv(
    request: Request,
    file: UploadFile = File(...),
    organization_id: UUID | None = Form(default=None),
    authorization: str | None = Header(default=None),
):
    if organization_id is None:
        # Render terminates requests directly for this service. Do not trust
        # caller-supplied forwarding headers: clients can spoof them and evade
        # IP-based quotas. If a trusted proxy is introduced, validate its peer
        # address before accepting a forwarded client IP.
        client_ip = request.client.host if request.client else "unknown"
        await _enforce_anonymous_csv_rate_limit(client_ip)
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(415, "Upload a .csv file.")
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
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
        return {"source": file.filename, **analysis}
    token = _token(authorization)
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
    record, frame = await _latest_saved_frame(_token(authorization), organization_id)
    return {
        "id": record["id"],
        "source": record["filename"],
        "created_at": record["created_at"],
        **analyze_frame(frame),
        "persisted": True,
    }


@app.get("/api/v1/analytics/records")
async def list_records(
    organization_id: UUID,
    q: str = Query(default="", max_length=120),
    industry: str = Query(default="", max_length=100),
    region: str = Query(default="", max_length=100),
    status: str = Query(default="", max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    authorization: str | None = Header(default=None),
):
    record, frame = await _latest_saved_frame(_token(authorization), organization_id)
    columns = _record_columns(frame)
    if not columns["company"]:
        raise HTTPException(422, "Company drilldowns require a recognized company-name column.")
    searchable = frame.astype(str).apply(lambda col: col.str.casefold())
    mask = pd.Series(True, index=frame.index)
    if q.strip():
        needle = q.strip().casefold()
        mask &= searchable.apply(lambda col: col.str.contains(needle, regex=False, na=False)).any(axis=1)
    for field, selected in (("industry", industry), ("region", region), ("status", status)):
        column = columns[field]
        if selected and column:
            mask &= frame[column].fillna("").astype(str).str.casefold().eq(selected.casefold())
    filtered = frame.loc[mask]
    total = int(len(filtered))
    start = (page - 1) * page_size
    page_frame = filtered.iloc[start:start + page_size]
    items = []
    for index, row in page_frame.iterrows():
        item = {str(key): _json_value(value) for key, value in row.items()}
        item["record_index"] = int(index)
        items.append(item)
    facets = {}
    for field in ("industry", "region", "status"):
        column = columns[field]
        facets[field] = sorted(frame[column].dropna().astype(str).unique().tolist()) if column else []
    return {
        "source": record["filename"],
        "created_at": record["created_at"],
        "columns": columns,
        "facets": facets,
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": items,
    }


@app.get("/api/v1/analytics/records/{record_index}")
async def get_record(
    record_index: int,
    organization_id: UUID,
    authorization: str | None = Header(default=None),
):
    record, frame = await _latest_saved_frame(_token(authorization), organization_id)
    if record_index < 0 or record_index >= len(frame):
        raise HTTPException(404, "Company record not found.")
    columns = _record_columns(frame)
    if not columns["company"]:
        raise HTTPException(422, "Company drilldowns require a recognized company-name column.")
    row = frame.iloc[record_index]
    return {
        "record_index": record_index,
        "source": record["filename"],
        "company_column": columns["company"],
        "details": {str(key): _json_value(value) for key, value in row.items()},
    }


@app.get("/api/v1/analytics/reports/executive")
async def executive_report(
    organization_id: UUID,
    authorization: str | None = Header(default=None),
):
    record, frame = await _latest_saved_frame(_token(authorization), organization_id)
    analysis = analyze_frame(frame)
    metrics = analysis["metrics"]
    columns = _record_columns(frame)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm, title="BizPilot AI Executive Report",
        author="BizPilot AI",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="SmallMuted", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#64748b")))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], textColor=colors.HexColor("#176b55"), spaceBefore=12, spaceAfter=6))
    story = [
        Paragraph("BizPilot AI", styles["Title"]),
        Paragraph("Executive portfolio report", styles["Heading2"]),
        Paragraph(f"Workspace dataset: {xml_escape(record['filename'])} · Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", styles["SmallMuted"]),
        Spacer(1, 8),
    ]
    revenue = metrics.get("total_revenue")
    kpis = [
        ["Companies / records", f"{metrics.get('entity_count', len(frame)):,}"],
        ["Total annual revenue" if metrics.get("revenue_label") == "Annual revenue" else "Total detected revenue", f"${revenue:,.0f}" if revenue is not None else "Not available"],
        ["Average revenue", f"${metrics['average_revenue']:,.0f}" if metrics.get("average_revenue") is not None else "Not available"],
        ["Active accounts", str(metrics.get("active_accounts", "Not available"))],
        ["Pending renewals", str(metrics.get("pending_accounts", "Not available"))],
        ["Inactive accounts", str(metrics.get("inactive_accounts", "Not available"))],
        ["Total employees", f"{metrics['total_employees']:,}" if metrics.get("total_employees") is not None else "Not available"],
    ]
    story += [Paragraph("Portfolio snapshot", styles["Section"]), Table(kpis, colWidths=[70 * mm, 85 * mm])]
    story[-1].setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f7f4")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1f2937")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dce7df")),
        ("PADDING", (0, 0), (-1, -1), 7),
    ]))

    def add_breakdown(title: str, entries: list[dict]):
        if not entries:
            return
        story.append(Paragraph(title, styles["Section"]))
        rows = [["Category", "Revenue"]]
        rows.extend([[str(item["name"]), f"${float(item['revenue']):,.0f}"] for item in entries])
        table = Table(rows, colWidths=[95 * mm, 60 * mm], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf4ef")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#176b55")),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (1, 1), (1, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#dce7df")),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(table)

    add_breakdown("Revenue by industry", metrics.get("revenue_by_industry", []))
    add_breakdown("Revenue by region", metrics.get("revenue_by_region", []))
    status_counts = metrics.get("account_status_counts", {})
    if status_counts:
        story.append(Paragraph("Account status", styles["Section"]))
        story.append(Table([["Status", "Companies"]] + [[str(k), str(v)] for k, v in status_counts.items()], colWidths=[95 * mm, 60 * mm]))
    if metrics.get("stale_accounts_90d") is not None:
        story.append(Paragraph(
            f"{metrics['stale_accounts_90d']} accounts have order dates more than 90 days before the latest order date in this dataset. This is a dataset-relative signal, not a live inactivity measurement.",
            styles["SmallMuted"],
        ))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Methodology and limitations", styles["Section"]))
    story.append(Paragraph(
        "Metrics are calculated from the latest saved CSV. No churn prediction, causal explanation, or revenue forecast is inferred when the source data does not support it.",
        styles["SmallMuted"],
    ))
    story.append(Paragraph(f"Rows analyzed: {len(frame):,} · Missing cells: {metrics.get('missing_cells', 0):,}", styles["SmallMuted"]))
    doc.build(story)
    pdf = buffer.getvalue()
    filename = f"bizpilot-executive-report-{datetime.now(timezone.utc).strftime('%Y%m%d')}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )


@app.post("/api/v1/analytics/ask")
async def ask_analyst(
    payload: AnalystRequest,
    authorization: str | None = Header(default=None),
):
    record, frame = await _latest_saved_frame(_token(authorization), payload.organization_id)
    return answer_question(frame, payload.question, record["filename"])


@app.get("/")
def root():
    return {"name": "BizPilot AI", "docs": "/docs", "health": "/health"}


# Use the shared Redis-backed limiter in all API workers. This intentionally
# replaces the legacy in-process limiter above; there is no local fallback.
from app.services import distributed_rate_limit as _distributed_rate_limit

_enforce_anonymous_csv_rate_limit = _distributed_rate_limit.enforce_anonymous_csv_rate_limit
