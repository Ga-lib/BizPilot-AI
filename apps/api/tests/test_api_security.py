import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main as api


client = TestClient(api.app)
# Security regression coverage for authenticated, tenant-scoped saved data.
# Keep this suite in CI whenever the security migration changes.
ORG_ID = "b20d0159-dbbe-4fdb-8d04-7cce3b94c86b"


@pytest.mark.parametrize(
    "path",
    [
        f"/api/v1/analytics/imports/latest?organization_id={ORG_ID}",
        f"/api/v1/analytics/records?organization_id={ORG_ID}",
        f"/api/v1/analytics/records/0?organization_id={ORG_ID}",
        f"/api/v1/analytics/reports/executive?organization_id={ORG_ID}",
    ],
)
def test_saved_data_endpoints_require_bearer_token(path):
    response = client.get(path)
    assert response.status_code == 401


def test_persistent_csv_upload_requires_bearer_token():
    response = client.post(
        "/api/v1/analytics/csv",
        data={"organization_id": ORG_ID},
        files={"file": ("sample.csv", b"Company_Name,Annual_Revenue_USD\nExample,100", "text/csv")},
    )
    assert response.status_code == 401


def test_oversized_csv_is_rejected_at_the_upload_limit(monkeypatch):
    monkeypatch.setattr(api, "MAX_UPLOAD_BYTES", 32)
    response = client.post(
        "/api/v1/analytics/csv",
        files={"file": ("large.csv", b"x" * 33, "text/csv")},
    )
    assert response.status_code == 413


def test_token_parser_rejects_missing_or_non_bearer_authorization():
    for value in (None, "", "Basic abc123", "Bearer   "):
        with pytest.raises(HTTPException) as error:
            api._token(value)
        assert error.value.status_code == 401


def _run_admin_check(monkeypatch, role, status_code=200):
    class FakeAsyncClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def get(self, *args, **kwargs):
            return SimpleNamespace(
                status_code=status_code,
                json=lambda: [{"role": role}] if status_code == 200 else [],
            )

    monkeypatch.setattr(api, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(api, "SUPABASE_KEY", "test-publishable-key")
    monkeypatch.setattr(
        api,
        "_request_user",
        AsyncMock(return_value={"id": "6a98d139-13f9-4003-a8c4-8c5e45e67111"}),
    )
    monkeypatch.setattr(api.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())
    return asyncio.run(api._require_org_admin("test-token", UUID(ORG_ID)))


@pytest.mark.parametrize("role", ["owner", "admin"])
def test_only_workspace_owners_and_admins_pass_import_authorization(monkeypatch, role):
    user = _run_admin_check(monkeypatch, role)
    assert user["id"] == "6a98d139-13f9-4003-a8c4-8c5e45e67111"


@pytest.mark.parametrize("role", ["member", "analyst", "viewer"])
def test_non_admin_workspace_roles_cannot_import(monkeypatch, role):
    with pytest.raises(HTTPException) as error:
        _run_admin_check(monkeypatch, role)
    assert error.value.status_code == 403


def test_membership_lookup_failure_fails_closed(monkeypatch):
    with pytest.raises(HTTPException) as error:
        _run_admin_check(monkeypatch, "owner", status_code=503)
    assert error.value.status_code == 403


def test_saved_import_lookup_is_scoped_to_requested_organization(monkeypatch):
    requests = []

    class FakeAsyncClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def get(self, url, **kwargs):
            requests.append((url, kwargs))
            if "/rest/v1/data_imports" in url:
                return SimpleNamespace(
                    status_code=200,
                    json=lambda: [{
                        "id": "b90a52d3-302e-49e4-a0a6-0a78cc9f7a0b",
                        "filename": "tenant.csv",
                        "storage_path": f"{ORG_ID}/import.csv",
                        "created_at": "2026-12-04T00:00:00Z",
                    }],
                )
            return SimpleNamespace(
                status_code=200,
                content=b"Company_Name,Annual_Revenue_USD\nExample,100\n",
            )

    monkeypatch.setattr(api, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(api, "SUPABASE_KEY", "test-publishable-key")
    monkeypatch.setattr(api, "_request_user", AsyncMock(return_value={"id": "test-user"}))
    monkeypatch.setattr(api.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())

    record, frame = asyncio.run(api._latest_saved_frame("test-access-token", UUID(ORG_ID)))

    metadata_url, metadata_request = next(
        item for item in requests if "/rest/v1/data_imports" in item[0]
    )
    assert metadata_request["params"]["organization_id"] == f"eq.{ORG_ID}"
    assert metadata_request["headers"]["Authorization"] == "Bearer test-access-token"
    assert record["filename"] == "tenant.csv"
    assert frame.iloc[0]["Company_Name"] == "Example"
