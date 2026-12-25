"""Accounts, sessions and workspaces. Every lookup is scoped to the signed-in user."""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
from uuid import UUID, uuid4

import psycopg
from fastapi import HTTPException

from app.db.connection import connect

SESSION_DAYS = 30
LOGIN_LIMIT, LOGIN_WINDOW_SECONDS = 10, 15 * 60
SIGNUP_LIMIT, SIGNUP_WINDOW_SECONDS = 200, 24 * 60 * 60
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}


def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)
    return f"{salt.hex()}:{digest.hex()}"


# Checked when an email is unknown, so both failures take the same time.
_DUMMY_HASH = _hash_password(secrets.token_hex(16))


def _password_matches(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.split(":", 1)[0])
    return hmac.compare_digest(_hash_password(password, salt), stored)


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalize_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 254 or not _EMAIL.fullmatch(email):
        raise HTTPException(422, "Enter a valid email address.")
    return email


def _limit(conn: psycopg.Connection, key: str, limit: int, window_seconds: int) -> None:
    row = conn.execute(
        """
        insert into rate_limits as r (key) values (%(key)s)
        on conflict (key) do update set
          hits = case when r.window_started < now() - make_interval(secs => %(window)s)
                      then 1 else r.hits + 1 end,
          window_started = case when r.window_started < now() - make_interval(secs => %(window)s)
                                then now() else r.window_started end
        returning hits
        """,
        {"key": key, "window": window_seconds},
    ).fetchone()
    conn.commit()  # Count the attempt even when the request fails afterwards.
    if row["hits"] > limit:
        raise HTTPException(429, "Too many attempts. Please try again later.")


def _start_session(conn: psycopg.Connection, user_id: UUID, email: str) -> dict:
    token = secrets.token_urlsafe(32)
    conn.execute("delete from sessions where expires_at < now()")
    conn.execute(
        "insert into sessions (token_hash, user_id, expires_at)"
        " values (%s, %s, now() + make_interval(days => %s))",
        (_digest(token), user_id, SESSION_DAYS),
    )
    return {
        "access_token": token,
        "expires_in": SESSION_DAYS * 24 * 60 * 60,
        "user": {"id": str(user_id), "email": email},
    }


def sign_up(email: str, password: str) -> dict:
    email = _normalize_email(email)
    with connect() as conn:
        _limit(conn, "signup", SIGNUP_LIMIT, SIGNUP_WINDOW_SECONDS)
        user_id = uuid4()
        created = conn.execute(
            "insert into users (id, email, password_hash) values (%s, %s, %s)"
            " on conflict (email) do nothing returning id",
            (user_id, email, _hash_password(password)),
        ).fetchone()
        if not created:
            raise HTTPException(409, "An account with this email already exists. Sign in instead.")
        return _start_session(conn, user_id, email)


def sign_in(email: str, password: str) -> dict:
    email = _normalize_email(email)
    with connect() as conn:
        _limit(conn, f"login:{_digest(email)}", LOGIN_LIMIT, LOGIN_WINDOW_SECONDS)
        user = conn.execute(
            "select id, password_hash from users where email = %s", (email,)
        ).fetchone()
        matches = _password_matches(password, user["password_hash"] if user else _DUMMY_HASH)
        if not user or not matches:
            raise HTTPException(401, "Email or password is incorrect.")
        conn.execute("delete from rate_limits where key = %s", (f"login:{_digest(email)}",))
        return _start_session(conn, user["id"], email)


def sign_out(token: str) -> None:
    with connect() as conn:
        conn.execute("delete from sessions where token_hash = %s", (_digest(token),))


def current_user(token: str) -> dict:
    with connect() as conn:
        user = conn.execute(
            "select u.id, u.email from sessions s join users u on u.id = s.user_id"
            " where s.token_hash = %s and s.expires_at > now()",
            (_digest(token),),
        ).fetchone()
    if not user:
        raise HTTPException(401, "Your session is invalid or expired. Please sign in again.")
    return user


def workspace_for(user_id: UUID) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "select o.id, o.name, m.role from organization_members m"
            " join organizations o on o.id = m.organization_id"
            " where m.user_id = %s order by m.created_at limit 1",
            (user_id,),
        ).fetchone()
    return {"id": str(row["id"]), "name": row["name"], "role": row["role"]} if row else None


def create_workspace(user_id: UUID, name: str) -> dict:
    with connect() as conn:
        # Locking the user row stops a double click from creating two workspaces.
        conn.execute("select 1 from users where id = %s for update", (user_id,))
        if conn.execute(
            "select 1 from organization_members where user_id = %s", (user_id,)
        ).fetchone():
            raise HTTPException(409, "You already have a workspace.")
        organization_id = uuid4()
        conn.execute(
            "insert into organizations (id, name, created_by) values (%s, %s, %s)",
            (organization_id, name, user_id),
        )
        conn.execute(
            "insert into organization_members (organization_id, user_id, role)"
            " values (%s, %s, 'owner')",
            (organization_id, user_id),
        )
    return {"id": str(organization_id), "name": name, "role": "owner"}


def require_admin(token: str, organization_id: UUID) -> dict:
    user = current_user(token)
    with connect() as conn:
        member = conn.execute(
            "select role from organization_members where organization_id = %s and user_id = %s",
            (organization_id, user["id"]),
        ).fetchone()
    if not member or member["role"] not in {"owner", "admin"}:
        raise HTTPException(403, "Only workspace owners and admins can import datasets.")
    return user
