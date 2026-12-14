"""Shared FastAPI dependency: who is calling? (token check, used by every protected route)."""
import logging
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings, get_settings
from .roles import Role
from .security import InvalidTokenError, decode_access_token

logger = logging.getLogger("auth")
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    username: str
    role: Role
    name: str


def current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
                 cfg: Annotated[Settings, Depends(get_settings)]) -> CurrentUser:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    try:
        claims = decode_access_token(credentials.credentials, cfg)
    except InvalidTokenError as exc:
        logger.info("token rejected: %s", exc)
        raise unauthorized
    return CurrentUser(username=claims["sub"], role=Role(claims["role"]), name=claims.get("name", claims["sub"]))
