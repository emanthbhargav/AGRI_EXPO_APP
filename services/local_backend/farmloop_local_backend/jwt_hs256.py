"""Minimal HS256 JSON Web Token helpers (stdlib only).

The local backend signs its own access tokens with a per-process or
configured secret. Only HS256 is supported; verification checks the header
algorithm, the signature (constant time) and the required ``exp`` claim.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any


class JwtError(Exception):
    """Raised when a token is malformed, has a bad signature, or expired."""

    def __init__(self, message: str, *, expired: bool = False) -> None:
        super().__init__(message)
        self.expired = expired


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    if not isinstance(segment, str) or not segment:
        raise JwtError("invalid token segment")
    padding = "=" * (-len(segment) % 4)
    try:
        return base64.urlsafe_b64decode(segment + padding)
    except Exception as exc:  # binascii.Error, ValueError
        raise JwtError("invalid base64url segment") from exc


def _compact_json(value: dict[str, Any]) -> bytes:
    return json.dumps(
        value, separators=(",", ":"), ensure_ascii=False, sort_keys=True
    ).encode("utf-8")


def encode(payload: dict[str, Any], secret: str) -> str:
    """Sign ``payload`` as an HS256 JWT."""
    if not isinstance(payload, dict):
        raise TypeError("JWT payload must be a dict")
    header = {"alg": "HS256", "typ": "JWT"}
    header_seg = _b64url_encode(_compact_json(header))
    payload_seg = _b64url_encode(
        json.dumps(
            payload, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
    )
    signing_input = f"{header_seg}.{payload_seg}".encode("ascii")
    signature = hmac.new(
        secret.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    return f"{header_seg}.{payload_seg}.{_b64url_encode(signature)}"


def decode(
    token: str,
    secret: str,
    *,
    now: float | None = None,
    leeway: float = 0.0,
) -> dict[str, Any]:
    """Verify ``token`` and return its payload.

    Raises :class:`JwtError` for any structural, signature, ``exp`` or
    algorithm problem. ``exp`` is required and must not be in the past.
    """
    if not isinstance(token, str):
        raise JwtError("token must be a string")
    parts = token.split(".")
    if len(parts) != 3:
        raise JwtError("malformed token")
    header_seg, payload_seg, sig_seg = parts
    if not header_seg or not payload_seg or not sig_seg:
        raise JwtError("malformed token")

    try:
        header = json.loads(_b64url_decode(header_seg))
    except JwtError:
        raise
    except Exception as exc:
        raise JwtError("invalid token header") from exc
    if not isinstance(header, dict) or header.get("alg") != "HS256":
        raise JwtError("unsupported jwt algorithm")

    expected = hmac.new(
        secret.encode("utf-8"),
        f"{header_seg}.{payload_seg}".encode("ascii"),
        hashlib.sha256,
    ).digest()
    actual = _b64url_decode(sig_seg)
    if not hmac.compare_digest(expected, actual):
        raise JwtError("invalid signature")

    try:
        payload = json.loads(_b64url_decode(payload_seg))
    except JwtError:
        raise
    except Exception as exc:
        raise JwtError("invalid token payload") from exc
    if not isinstance(payload, dict):
        raise JwtError("invalid token payload")

    exp = payload.get("exp")
    if exp is None:
        raise JwtError("missing exp claim")
    if isinstance(exp, bool) or not isinstance(exp, (int, float)):
        raise JwtError("invalid exp claim")
    current = time.time() if now is None else now
    if current > float(exp) + float(leeway):
        raise JwtError("token expired", expired=True)
    return payload
