import secrets

from .tokens import sha256

PREFIX = "anv_live_"


def new_api_key() -> tuple[str, str, str]:
    """Return (secret shown once, display prefix, sha256 hash stored)."""
    secret = PREFIX + secrets.token_urlsafe(32)
    return secret, f"{PREFIX}••••{secret[-4:]}", sha256(secret)
