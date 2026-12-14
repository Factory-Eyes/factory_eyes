"""Settings read from environment variables. No secret is ever hardcoded."""
import os
from dataclasses import dataclass
from functools import lru_cache

MIN_SECRET_LENGTH = 32


@dataclass(frozen=True)
class Settings:
    jwt_secret: str
    jwt_algorithm: str
    access_token_expire_minutes: int
    jwt_issuer: str
    jwt_audience: str
    demo_password: str | None
    database_url: str | None


@lru_cache
def get_settings() -> Settings:
    secret = os.environ.get("JWT_SECRET", "")
    if len(secret) < MIN_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET must be set and at least {MIN_SECRET_LENGTH} characters long. "
            "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
        )
    return Settings(
        jwt_secret=secret,
        jwt_algorithm="HS256",
        access_token_expire_minutes=int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "30")),
        jwt_issuer=os.environ.get("JWT_ISSUER", "factory-eyes-auth"),
        jwt_audience=os.environ.get("JWT_AUDIENCE", "factory-eyes-api"),
        demo_password=os.environ.get("AUTH_DEMO_PASSWORD") or None,
        database_url=os.environ.get("DATABASE_URL") or None,
    )
