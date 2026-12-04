import asyncio
import math
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError as RedisConnectionError

from app import main as api


client = TestClient(api.app)
# Security regression coverage for authenticated, tenant-scoped saved data.
ORG_ID = "b20d0159-dbbe-4fdb-8d04-7cce3b94c86b"


class FakeRedis:
    """Shared Redis-like store for deterministic endpoint tests."""

    def __init__(self):
        self.hits = {}

    async def eval(self, script, numkeys, key, window_ms, limit, member):
        assert numkeys == 1
        assert "redis.call('TIME')" in script
        now = time.monotonic() * 1000
        recent = [
            hit for hit in self.hits.get(key, [])
            if now - hit < int(window_ms)
        ]
        if len(recent) >= int(limit):
            retry_after = max(1, math.ceil((recent[0] + int(window_ms) - now) / 1000))
            self.hits[key] = recent
            return [0, retry_after]
        recent.append(now)
        self.hits[key] = recent
        return [1, 0]


@pytest.fixture(autouse=True)
def fake_shared_redis(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://redis.test:6379/0")
    monkeypatch.setattr(api._distributed_rate_limit, "_REDIS_CLIENT", FakeRedis())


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


def test_other_tenant_import_hidden_by_rls_before_storage_read(monkeypatch):
    requests = []

    class FakeAsyncClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def get(self, url, **kwargs):
            requests.append((url, kwargs))
            return SimpleNamespace(status_code=200, json=lambda: [])

    monkeypatch.setattr(api, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(api, "SUPABASE_KEY", "test-publishable-key")
    monkeypatch.setattr(api, "_request_user", AsyncMock(return_value={"id": "account-b"}))
    monkeypatch.setattr(api.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())

    with pytest.raises(HTTPException) as error:
        asyncio.run(api._latest_saved_frame("account-b-token", UUID(ORG_ID)))

    assert error.value.status_code == 404
    assert len(requests) == 1
    assert "/rest/v1/data_imports" in requests[0][0]
    assert requests[0][1]["headers"]["Authorization"] == "Bearer account-b-token"


def test_saved_csv_storage_read_uses_callers_token_and_respects_storage_denial(monkeypatch):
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
                        "created_at": "2026-12-05T00:00:00Z",
                    }],
                )
            return SimpleNamespace(
                status_code=403,
                json=lambda: {"message": "Storage access denied by policy"},
            )

    monkeypatch.setattr(api, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(api, "SUPABASE_KEY", "test-publishable-key")
    monkeypatch.setattr(api, "_request_user", AsyncMock(return_value={"id": "account-b"}))
    monkeypatch.setattr(api.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())

    with pytest.raises(HTTPException) as error:
        asyncio.run(api._latest_saved_frame("account-b-token", UUID(ORG_ID)))

    assert error.value.status_code == 403
    assert len(requests) == 2
    storage_url, storage_request = requests[1]
    assert f"/storage/v1/object/{api.IMPORT_BUCKET}/{ORG_ID}/import.csv" in storage_url
    assert storage_request["headers"]["Authorization"] == "Bearer account-b-token"


def test_business_analyst_endpoint_requires_bearer_token():
    response = client.post(
        "/api/v1/analytics/ask",
        json={"organization_id": ORG_ID, "question": "Which company has the highest revenue?"},
    )
    assert response.status_code == 401


def test_anonymous_csv_analysis_is_rate_limited_per_client():
    for _ in range(5):
        response = client.post(
            "/api/v1/analytics/csv",
            files={"file": ("sample.csv", b"Company,Revenue\nExample,100\n", "text/csv")},
            headers={"CF-Connecting-IP": f"198.51.100.{_ + 1}"},
        )
        assert response.status_code == 200

    limited = client.post(
        "/api/v1/analytics/csv",
        files={"file": ("sample.csv", b"Company,Revenue\nExample,100\n", "text/csv")},
        headers={"CF-Connecting-IP": "203.0.113.99"},
    )
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) >= 1


def test_redis_outage_fails_closed(monkeypatch):
    class BrokenRedis:
        async def eval(self, *args, **kwargs):
            raise RedisConnectionError("redis unavailable")

    monkeypatch.setattr(api._distributed_rate_limit, "_REDIS_CLIENT", BrokenRedis())
    response = client.post(
        "/api/v1/analytics/csv",
        files={"file": ("sample.csv", b"Company,Revenue\nExample,100\n", "text/csv")},
    )
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "5"


def test_missing_redis_url_fails_closed(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.setattr(api._distributed_rate_limit, "_REDIS_CLIENT", None)
    response = client.post(
        "/api/v1/analytics/csv",
        files={"file": ("sample.csv", b"Company,Revenue\nExample,100\n", "text/csv")},
    )
    assert response.status_code == 503


def test_persistent_csv_imports_are_not_subject_to_anonymous_limit(monkeypatch):
    monkeypatch.setattr(api, "_enforce_anonymous_csv_rate_limit", AsyncMock(
        side_effect=AssertionError("authenticated imports must not use anonymous limit")
    ))
    response = client.post(
        "/api/v1/analytics/csv",
        data={"organization_id": ORG_ID},
        files={"file": ("sample.csv", b"Company,Revenue\nExample,100\n", "text/csv")},
    )
    assert response.status_code == 401



def test_redis_lua_limit_is_atomic_across_independent_clients(monkeypatch):
    import os
    from uuid import uuid4

    import redis.asyncio as redis_asyncio

    redis_url = os.getenv("TEST_REDIS_URL")
    if not redis_url:
        pytest.skip("Set TEST_REDIS_URL to run the real Redis integration test.")

    limiter = api._distributed_rate_limit
    first_client = redis_asyncio.from_url(redis_url, decode_responses=True)
    second_client = redis_asyncio.from_url(redis_url, decode_responses=True)
    key = f"bizpilot:rate-limit:integration:{uuid4().hex}"

    async def exercise():
        async def attempt(redis_client, index):
            return await redis_client.eval(
                limiter._RATE_LIMIT_LUA,
                1,
                key,
                limiter.ANONYMOUS_CSV_RATE_WINDOW_MS,
                limiter.ANONYMOUS_CSV_RATE_LIMIT,
                f"request-{index}",
            )

        try:
            results = await asyncio.gather(*(
                attempt(first_client if index % 2 == 0 else second_client, index)
                for index in range(12)
            ))
            return results
        finally:
            await first_client.aclose()
            await second_client.aclose()
            limiter._REDIS_CLIENT = None

    results = asyncio.run(exercise())
    assert sum(int(result[0]) == 1 for result in results) == 5
    assert sum(int(result[0]) == 0 for result in results) == 7
