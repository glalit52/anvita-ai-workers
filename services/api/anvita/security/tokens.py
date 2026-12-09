"""Short-lived JWT access tokens and opaque, hashed refresh tokens."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt

from ..config import get_settings

ALGORITHM = "HS256"
ISSUER = "anvita"


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(seconds=s.access_token_ttl_seconds),
        "typ": "access",
    }
    return jwt.encode(claims, s.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    s = get_settings()
    claims = jwt.decode(
        token, s.jwt_secret.get_secret_value(), algorithms=[ALGORITHM], issuer=ISSUER, options={"require": ["exp", "sub", "sid"]}
    )
    if claims.get("typ") != "access":
        raise jwt.InvalidTokenError("wrong token type")
    return claims


def new_refresh_token() -> tuple[str, str]:
    """Return (token, sha256 hash). Only the hash is stored."""
    token = secrets.token_urlsafe(48)
    return token, sha256(token)


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()
