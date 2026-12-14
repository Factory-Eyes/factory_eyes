"""Password hashing (bcrypt) and JWT issue/validation."""
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import Settings
from .roles import Role

BCRYPT_ROUNDS = 12
BCRYPT_MAX_BYTES = 72  # bcrypt only looks at the first 72 bytes, so longer passwords are refused


class InvalidTokenError(Exception):
    """Raised for any token that is malformed, tampered, expired or otherwise not acceptable."""


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_BYTES:
        raise ValueError("password is longer than 72 bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_BYTES:
        return False
    return bcrypt.checkpw(raw, password_hash.encode("ascii"))


def create_access_token(username: str, role: Role, settings: Settings,
                        now: datetime | None = None, name: str | None = None) -> tuple[str, int]:
    """Return (signed JWT, lifetime in seconds)."""
    now = now or datetime.now(timezone.utc)
    lifetime = timedelta(minutes=settings.access_token_expire_minutes)
    claims = {
        "sub": username,
        "name": name or username,  # display name for the top bar
        "role": role.value,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "nbf": now,
        "exp": now + lifetime,
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, int(lifetime.total_seconds())


def decode_access_token(token: str, settings: Settings) -> dict:
    """Validate signature, algorithm, expiry, issuer, audience and role. Raise InvalidTokenError otherwise."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],  # pinned: blocks alg=none and algorithm swaps
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "sub", "role", "iss", "aud"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise InvalidTokenError("token expired") from exc
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("invalid token") from exc
    try:
        Role(claims["role"])
    except ValueError as exc:
        raise InvalidTokenError("unknown role") from exc
    return claims
