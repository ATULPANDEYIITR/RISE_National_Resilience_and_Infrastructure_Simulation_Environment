"""Environment-backed settings for the multi-user RISE API."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    jwt_secret: str
    jwt_issuer: str = "rise-national-resilience"
    jwt_audience: str = "rise-api"
    access_token_minutes: int = 15
    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    allowed_hosts: tuple[str, ...] = ("localhost", "127.0.0.1", "testserver")

    @classmethod
    def from_env(cls) -> "Settings":
        database_url = os.getenv("DATABASE_URL", "").strip()
        jwt_secret = os.getenv("RISE_JWT_SECRET", "")
        if not database_url:
            raise RuntimeError("DATABASE_URL is required. Configure PostgreSQL before starting RISE.")
        if not (database_url.startswith("postgresql+psycopg://") or database_url.startswith("sqlite:///")):
            raise RuntimeError("DATABASE_URL must use postgresql+psycopg:// (SQLite is supported for tests only).")
        if len(jwt_secret.encode("utf-8")) < 32:
            raise RuntimeError("RISE_JWT_SECRET must contain at least 32 bytes.")
        try:
            token_minutes = int(os.getenv("RISE_ACCESS_TOKEN_MINUTES", "15"))
            max_failures = int(os.getenv("RISE_LOGIN_MAX_FAILURES", "5"))
            lockout_minutes = int(os.getenv("RISE_LOGIN_LOCKOUT_MINUTES", "15"))
        except ValueError as exc:
            raise RuntimeError("Authentication timing settings must be integers.") from exc
        if not 5 <= token_minutes <= 60:
            raise RuntimeError("RISE_ACCESS_TOKEN_MINUTES must be between 5 and 60.")
        if not 3 <= max_failures <= 20:
            raise RuntimeError("RISE_LOGIN_MAX_FAILURES must be between 3 and 20.")
        if not 1 <= lockout_minutes <= 120:
            raise RuntimeError("RISE_LOGIN_LOCKOUT_MINUTES must be between 1 and 120.")
        raw_hosts = os.getenv("RISE_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
        allowed_hosts = tuple(item.strip() for item in raw_hosts.split(",") if item.strip())
        if not allowed_hosts:
            raise RuntimeError("RISE_ALLOWED_HOSTS must contain at least one host.")
        return cls(
            database_url=database_url,
            jwt_secret=jwt_secret,
            jwt_issuer=os.getenv("RISE_JWT_ISSUER", "rise-national-resilience"),
            jwt_audience=os.getenv("RISE_JWT_AUDIENCE", "rise-api"),
            access_token_minutes=token_minutes,
            login_max_failures=max_failures,
            login_lockout_minutes=lockout_minutes,
            allowed_hosts=allowed_hosts,
        )
