"""Accounts and tenant isolation against a real Postgres database."""
import os
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import main as api
from app.services import accounts, imports

DATABASE_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not DATABASE_URL, reason="Set TEST_DATABASE_URL to run the database tests."
)
PASSWORD = "correct-horse-battery"
CSV = b"Company_Name,Industry,Annual_Revenue_USD\nExample,Retail,100\nOther,Energy,300\n"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    client = TestClient(api.app)
    client.get("/api/v1/auth/me", headers={"Authorization": "Bearer warm-up"})
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("truncate users, rate_limits cascade")
    return client


def _account(client, workspace=True):
    email = f"{uuid4().hex}@example.com"
    response = client.post("/api/v1/auth/signup", json={"email": email, "password": PASSWORD})
    assert response.status_code == 201
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    organization_id = None
    if workspace:
        created = client.post("/api/v1/workspaces", json={"name": " Acme "}, headers=headers)
        assert created.status_code == 201
        assert created.json()["name"] == "Acme"
        organization_id = created.json()["id"]
    return email, headers, organization_id


def _upload(client, headers, organization_id, content=CSV, name="tenant.csv"):
    return client.post(
        "/api/v1/analytics/csv",
        data={"organization_id": organization_id},
        files={"file": (name, content, "text/csv")},
        headers=headers,
    )


def test_sign_in_me_and_sign_out(client):
    email, _, organization_id = _account(client)
    session = client.post(
        "/api/v1/auth/login", json={"email": f" {email.upper()} ", "password": PASSWORD}
    )
    assert session.status_code == 200
    headers = {"Authorization": f"Bearer {session.json()['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=headers).json()
    assert me["user"]["email"] == email
    assert me["workspace"] == {"id": organization_id, "name": "Acme", "role": "owner"}
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_secrets_are_stored_hashed(client):
    _, headers, _ = _account(client, workspace=False)
    token = headers["Authorization"].split()[1]
    with psycopg.connect(DATABASE_URL) as conn:
        assert PASSWORD not in conn.execute("select password_hash from users").fetchone()[0]
        assert conn.execute("select token_hash from sessions").fetchone()[0] != token


def test_wrong_password_and_unknown_email_look_the_same(client):
    email, _, _ = _account(client, workspace=False)
    wrong = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})
    unknown = client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong-password"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_duplicate_email_and_bad_input_are_rejected(client):
    email, _, _ = _account(client, workspace=False)
    signup = lambda **body: client.post("/api/v1/auth/signup", json=body).status_code
    assert signup(email=email, password=PASSWORD) == 409
    assert signup(email="not-an-email", password=PASSWORD) == 422
    assert signup(email="a@example.com", password="short") == 422


def test_repeated_failed_logins_are_limited(client):
    email, _, _ = _account(client, workspace=False)
    attempt = lambda: client.post(
        "/api/v1/auth/login", json={"email": email, "password": "wrong-password"}
    ).status_code
    assert [attempt() for _ in range(accounts.LOGIN_LIMIT)] == [401] * accounts.LOGIN_LIMIT
    assert attempt() == 429


def test_expired_session_is_rejected(client):
    _, headers, _ = _account(client)
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("update sessions set expires_at = now() - interval '1 second'")
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_one_workspace_per_account(client):
    _, headers, _ = _account(client)
    again = client.post("/api/v1/workspaces", json={"name": "Second"}, headers=headers)
    assert again.status_code == 409


def test_import_is_saved_and_powers_every_view(client):
    _, headers, organization_id = _account(client)
    query = {"organization_id": organization_id}
    assert client.get("/api/v1/analytics/imports/latest", params=query, headers=headers).status_code == 404
    assert _upload(client, headers, organization_id).status_code == 200
    latest = client.get("/api/v1/analytics/imports/latest", params=query, headers=headers).json()
    assert latest["source"] == "tenant.csv" and latest["row_count"] == 2
    records = client.get("/api/v1/analytics/records", params=query, headers=headers).json()
    assert records["total"] == 2
    detail = client.get("/api/v1/analytics/records/0", params=query, headers=headers).json()
    assert detail["details"]["Company_Name"] == "Example"
    report = client.get("/api/v1/analytics/reports/executive", params=query, headers=headers)
    assert report.content.startswith(b"%PDF")
    answer = client.post(
        "/api/v1/analytics/ask",
        json={"organization_id": organization_id, "question": "Which industry has the highest revenue?"},
        headers=headers,
    ).json()
    assert "Energy" in answer["answer"]


def test_other_workspaces_are_hidden(client):
    _, owner, organization_id = _account(client)
    _, stranger, _ = _account(client)
    assert _upload(client, owner, organization_id).status_code == 200
    assert _upload(client, stranger, organization_id).status_code == 403
    query = {"organization_id": organization_id}
    for path in ("imports/latest", "records", "records/0", "reports/executive"):
        response = client.get(f"/api/v1/analytics/{path}", params=query, headers=stranger)
        assert response.status_code == 404, path
    asked = client.post(
        "/api/v1/analytics/ask",
        json={"organization_id": organization_id, "question": "What is the total revenue?"},
        headers=stranger,
    )
    assert asked.status_code == 404


@pytest.mark.parametrize("role,status", [("admin", 200), ("analyst", 403), ("viewer", 403)])
def test_only_admins_can_import(client, role, status):
    _, _, organization_id = _account(client)
    email, member, _ = _account(client, workspace=False)
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute(
            "insert into organization_members (organization_id, user_id, role)"
            " select %s, id, %s from users where email = %s",
            (organization_id, role, email),
        )
    assert _upload(client, member, organization_id).status_code == status


def test_old_imports_are_trimmed(client):
    _, headers, organization_id = _account(client)
    for number in range(imports.IMPORTS_KEPT_PER_WORKSPACE + 2):
        assert _upload(client, headers, organization_id, name=f"{number}.csv").status_code == 200
    with psycopg.connect(DATABASE_URL) as conn:
        names = [row[0] for row in conn.execute("select filename from data_imports order by created_at")]
    assert names == ["2.csv", "3.csv", "4.csv"]


def test_missing_or_unreachable_database_fails_closed(client, monkeypatch):
    headers = {"Authorization": "Bearer anything"}
    monkeypatch.delenv("DATABASE_URL")
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 503
    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none")
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 503
