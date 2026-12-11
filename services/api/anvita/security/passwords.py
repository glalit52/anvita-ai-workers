from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_ph = PasswordHasher()  # argon2id, library defaults (OWASP-aligned)

MIN_LENGTH = 10


def validate_password(password: str) -> str | None:
    """Return an error message if the password is too weak, else None."""
    if len(password) < MIN_LENGTH:
        return f"Password must be at least {MIN_LENGTH} characters"
    if password.lower() == password or not any(c.isdigit() for c in password):
        return "Password must include an uppercase letter and a number"
    return None


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False
