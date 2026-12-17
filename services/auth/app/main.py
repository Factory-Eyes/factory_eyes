"""FastAPI app for the auth service.

Login now happens in Keycloak (single sign-on). This service no longer sees
passwords and no longer makes tokens. It only:
  - checks Keycloak tokens (app/security.py, app/deps.py)
  - decides what each role may do (app/rbac.py)
Routes follow F's OpenAPI file: base path /api/v1.
"""
import os
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import get_settings
from .deps import CurrentUser, current_user
from .rbac import permissions_for
from .security import TokenVerifier

API_PREFIX = "/api/v1"  # the "servers" base URL in F's OpenAPI file


class UserInfo(BaseModel):          # OpenAPI schema "User"
    username: str
    name: str
    role: str


class MyPermissions(BaseModel):
    username: str
    role: str
    permissions: list[str]


def create_app(verifier: TokenVerifier | None = None) -> FastAPI:
    if verifier is None:
        verifier = TokenVerifier(get_settings())  # fails fast if OIDC_ISSUER is missing

    app = FastAPI(title="Factory Eyes Auth Service", version="0.3.0")
    app.state.verifier = verifier

    # Let the frontend (another port = another "origin") call this service from the browser.
    origins = [o.strip() for o in os.environ.get(
        "CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                       allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])

    # Service health check for Docker. Not under /api/v1 (there, /health means machine health).
    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    auth = APIRouter(prefix=f"{API_PREFIX}/auth", tags=["auth"])

    @auth.get("/me", response_model=UserInfo)
    def me(user: Annotated[CurrentUser, Depends(current_user)]) -> UserInfo:
        return UserInfo(username=user.username, name=user.name, role=user.role.value)

    @auth.get("/permissions", response_model=MyPermissions)
    def my_permissions(user: Annotated[CurrentUser, Depends(current_user)]) -> MyPermissions:
        """The frontend uses this to decide which screens and buttons to show.
        The backend still checks every request; hiding a button is not security."""
        perms = sorted(p.value for p in permissions_for(user.role))
        return MyPermissions(username=user.username, role=user.role.value, permissions=perms)

    app.include_router(auth)
    return app


app = create_app()
