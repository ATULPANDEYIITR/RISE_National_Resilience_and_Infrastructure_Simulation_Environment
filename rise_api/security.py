"""Argon2id password hashing and short-lived signed access tokens."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from .config import Settings

_hasher = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1, hash_len=32, salt_len=16)
_DUMMY_HASH = _hasher.hash("RISE dummy account password - not a real credential")


def validate_password(password: str) -> None:
    if not isinstance(password, str) or len(password) < 12 or len(password) > 128:
        raise ValueError("Passwords must contain between 12 and 128 characters.")


def hash_password(password: str) -> str:
    validate_password(password)
    return _hasher.hash(password)


def verify_password(password: str, encoded_hash: str | None) -> bool:
    try:
        return _hasher.verify(encoded_hash or _DUMMY_HASH, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError, TypeError):
        return False


def create_access_token(user, settings: Settings) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.access_token_minutes)
    claims = {
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "sub": str(user.id),
        "ver": user.auth_version,
        "iat": now,
        "nbf": now,
        "exp": expires,
        "jti": str(uuid4()),
    }
    token = jwt.encode(claims, settings.jwt_secret, algorithm="HS256")
    return token, int((expires - now).total_seconds())


def decode_access_token(token: str, settings: Settings) -> dict:
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=["HS256"],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"require": ["iss", "aud", "sub", "ver", "iat", "nbf", "exp", "jti"]},
        leeway=5,
    )
