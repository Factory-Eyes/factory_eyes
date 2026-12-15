"""Shared FastAPI dependency: who is calling? (token check, used by every protected route)."""
import logging
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .roles import Role
from .security import (
    InvalidTokenError,
    KeyServerUnavailableError,
    NoRoleError,
    TokenVerifier,
    role_from_claims,
)

logger = logging.getLogger("auth")
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    username: str
    role: Role
    name: str


def current_user(request: Request,
                 credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> CurrentUser:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    verifier: TokenVerifier = request.app.state.verifier
    try:
        claims = verifier.verify(credentials.credentials)
        role = role_from_claims(claims)
    except InvalidTokenError as exc:
        logger.info("token rejected: %s", exc)
        raise unauthorized from None
    except NoRoleError:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Your account has no Factory Eyes role") from None
    except KeyServerUnavailableError as exc:
        logger.error("cannot reach Keycloak for public keys: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="Login service unavailable, try again shortly") from None
    username = claims.get("preferred_username") or claims["sub"]
    return CurrentUser(username=username, role=role, name=claims.get("name") or username)
