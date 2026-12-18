"""Local GoTrue-compatible auth subset for the Farm Loop H0 app.

Endpoints implemented (the only ones the Flutter client calls):

* ``POST /auth/v1/token?grant_type=password``   email/password login
* ``POST /auth/v1/token?grant_type=refresh_token``  rotate refresh token
* ``GET  /auth/v1/user``                        current user (Bearer JWT)
* ``POST /auth/v1/logout``                      204, drops refresh tokens

Passwords are verified against ``auth.users.encrypted_password`` using
pgcrypto ``crypt(password, encrypted_password)`` (the same bcrypt format the
seed writes). Access tokens are HS256 JWTs signed with the backend secret and
valid for one year; refresh tokens live in an in-memory map for the life of the
process. Nothing secret (password, password hash, access/refresh token, JWT
secret) is ever logged.
"""

from __future__ import annotations

import secrets
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import psycopg

from . import jwt_hs256
from .db import Database

ACCESS_TOKEN_TTL_SECONDS = 365 * 24 * 60 * 60  # ~1 year
_MAX_REFRESH_TOKENS = 2048


class AuthError(Exception):
    """GoTrue-style error: HTTP status + legacy ``error_code`` + ``msg``."""

    def __init__(self, status: int, error_code: str, msg: str) -> None:
        super().__init__(msg)
        self.status = int(status)
        self.error_code = error_code
        self.msg = msg

    def to_dict(self) -> dict[str, Any]:
        # No x-supabase-api-version response header is sent, so gotrue reads
        # ``error_code``; ``code`` stays the legacy numeric HTTP status.
        return {
            "code": self.status,
            "error_code": self.error_code,
            "msg": self.msg,
        }


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


class AuthService:
    def __init__(self, db: Database, jwt_secret: str) -> None:
        if not jwt_secret:
            raise ValueError("jwt_secret is required")
        self.db = db
        self._jwt_secret = jwt_secret
        self._refresh_tokens: dict[str, str] = {}
        self._lock = threading.Lock()

    # -- database lookups (owner connection, auth.users only) -------------

    def _user_row_by_email(self, email: str, password: str) -> dict[str, Any] | None:
        query = (
            "select id, email, raw_app_meta_data, raw_user_meta_data, aud, "
            "       role, email_confirmed_at, created_at, updated_at, "
            "       (encrypted_password is not null and "
            "        crypt(%s, encrypted_password) = encrypted_password) "
            "         as password_ok "
            "from auth.users where lower(email) = lower(%s) limit 1"
        )
        try:
            with self.db.admin() as conn:
                return conn.execute(query, (password, email)).fetchone()
        except psycopg.Error as exc:
            raise AuthError(
                500, "unexpected_failure", "Authentication service unavailable"
            ) from exc

    def _user_row_by_id(self, user_id: str) -> dict[str, Any] | None:
        query = (
            "select id, email, raw_app_meta_data, raw_user_meta_data, aud, "
            "       role, email_confirmed_at, created_at, updated_at "
            "from auth.users where id = %s limit 1"
        )
        try:
            with self.db.admin() as conn:
                return conn.execute(query, (user_id,)).fetchone()
        except psycopg.Error as exc:
            raise AuthError(
                500, "unexpected_failure", "Authentication service unavailable"
            ) from exc

    # -- JSON shapes ------------------------------------------------------

    @staticmethod
    def _user_json(
        row: dict[str, Any], *, last_sign_in_at: datetime | None = None
    ) -> dict[str, Any]:
        user_id = str(row["id"])
        email = row.get("email")
        app_meta = row.get("raw_app_meta_data")
        if not isinstance(app_meta, dict):
            app_meta = {}
        user_meta = row.get("raw_user_meta_data")
        if not isinstance(user_meta, dict):
            user_meta = {}
        created_at = _iso(row.get("created_at")) or datetime.now(
            timezone.utc
        ).isoformat()
        updated_at = _iso(row.get("updated_at")) or created_at
        email_confirmed_at = _iso(row.get("email_confirmed_at"))
        last_sign_in = _iso(last_sign_in_at)
        identity = {
            "identity_id": user_id,
            "id": user_id,
            "user_id": user_id,
            "identity_data": {
                "email": email,
                "email_verified": email_confirmed_at is not None,
                "phone_verified": False,
                "sub": user_id,
            },
            "provider": "email",
            "last_sign_in_at": last_sign_in,
            "created_at": created_at,
            "updated_at": updated_at,
            "email": email,
        }
        return {
            "id": user_id,
            "aud": row.get("aud") or "authenticated",
            "role": row.get("role") or "authenticated",
            "email": email,
            "email_confirmed_at": email_confirmed_at,
            "confirmed_at": email_confirmed_at,
            "phone": "",
            "phone_confirmed_at": None,
            "last_sign_in_at": last_sign_in,
            "app_metadata": app_meta,
            "user_metadata": user_meta,
            "identities": [identity],
            "created_at": created_at,
            "updated_at": updated_at,
            "is_anonymous": False,
        }

    def _issue_session(self, row: dict[str, Any]) -> dict[str, Any]:
        user_id = str(row["id"])
        now = int(time.time())
        expires_at = now + ACCESS_TOKEN_TTL_SECONDS
        refresh_token = secrets.token_urlsafe(32)
        with self._lock:
            self._refresh_tokens[refresh_token] = user_id
            while len(self._refresh_tokens) > _MAX_REFRESH_TOKENS:
                oldest = next(iter(self._refresh_tokens))
                self._refresh_tokens.pop(oldest, None)

        payload = {
            "aud": row.get("aud") or "authenticated",
            "exp": expires_at,
            "iat": now,
            "sub": user_id,
            "email": row.get("email"),
            "role": "authenticated",
            "app_metadata": row.get("raw_app_meta_data")
            if isinstance(row.get("raw_app_meta_data"), dict)
            else {},
            "user_metadata": row.get("raw_user_meta_data")
            if isinstance(row.get("raw_user_meta_data"), dict)
            else {},
            "session_id": str(uuid.uuid4()),
            "is_anonymous": False,
        }
        access_token = jwt_hs256.encode(payload, self._jwt_secret)
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": ACCESS_TOKEN_TTL_SECONDS,
            "expires_at": expires_at,
            "refresh_token": refresh_token,
            "user": self._user_json(
                row, last_sign_in_at=datetime.now(timezone.utc)
            ),
        }

    # -- token verification ----------------------------------------------

    def verify_access_token(self, token: str) -> dict[str, Any]:
        """Return JWT claims for a valid token or raise :class:`AuthError`."""
        try:
            claims = jwt_hs256.decode(token, self._jwt_secret)
        except jwt_hs256.JwtError as exc:
            message = "JWT expired" if exc.expired else "JWT invalid"
            raise AuthError(401, "bad_jwt", message) from None
        sub = claims.get("sub")
        if not isinstance(sub, str):
            raise AuthError(401, "bad_jwt", "JWT invalid")
        try:
            uuid.UUID(sub)
        except (ValueError, AttributeError, TypeError):
            raise AuthError(401, "bad_jwt", "JWT invalid") from None
        return claims

    def resolve_user_id(self, token: str) -> str:
        claims = self.verify_access_token(token)
        return str(uuid.UUID(str(claims["sub"])))

    # -- endpoint operations ---------------------------------------------

    def sign_in_with_password(self, body: Any) -> dict[str, Any]:
        if not isinstance(body, dict):
            raise AuthError(400, "validation_failed", "Invalid request body")
        email = body.get("email")
        password = body.get("password")
        if not isinstance(email, str) or not email.strip():
            raise AuthError(400, "validation_failed", "Email is required")
        if not isinstance(password, str) or not password:
            raise AuthError(400, "validation_failed", "Password is required")
        row = self._user_row_by_email(email.strip(), password)
        if row is None or row.get("password_ok") is not True:
            raise AuthError(
                400, "invalid_credentials", "Invalid login credentials"
            )
        if row.get("email_confirmed_at") is None:
            raise AuthError(400, "email_not_confirmed", "Email not confirmed")
        return self._issue_session(row)

    def refresh_access_token(self, body: Any) -> dict[str, Any]:
        if not isinstance(body, dict):
            raise AuthError(400, "validation_failed", "Invalid request body")
        refresh_token = body.get("refresh_token")
        if not isinstance(refresh_token, str) or not refresh_token:
            raise AuthError(
                400,
                "refresh_token_not_found",
                "Invalid Refresh Token: Refresh Token Not Found",
            )
        with self._lock:
            user_id = self._refresh_tokens.pop(refresh_token, None)
        if user_id is None:
            raise AuthError(
                400,
                "refresh_token_not_found",
                "Invalid Refresh Token: Refresh Token Not Found",
            )
        row = self._user_row_by_id(user_id)
        if row is None or row.get("email_confirmed_at") is None:
            raise AuthError(
                400,
                "refresh_token_not_found",
                "Invalid Refresh Token: Refresh Token Not Found",
            )
        return self._issue_session(row)

    def get_user(self, token: str) -> dict[str, Any]:
        user_id = self.resolve_user_id(token)
        row = self._user_row_by_id(user_id)
        if row is None:
            raise AuthError(
                401, "user_not_found", "User from sub claim in JWT does not exist"
            )
        return self._user_json(row)

    def logout(self, token: str | None) -> None:
        """Best-effort: drop refresh tokens for the token's subject."""
        if not token:
            return
        try:
            user_id = self.resolve_user_id(token)
        except AuthError:
            return
        with self._lock:
            stale = [
                key
                for key, owner in self._refresh_tokens.items()
                if owner == user_id
            ]
            for key in stale:
                self._refresh_tokens.pop(key, None)
