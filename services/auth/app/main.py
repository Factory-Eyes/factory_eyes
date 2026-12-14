"""FastAPI app for the auth service.

Routes follow F's OpenAPI file: base path /api/v1, so login is POST /api/v1/auth/login.
Part 1 (W2): login, /auth/me
Part 2 (W3): RBAC (app/rbac.py), /auth/permissions, admin user management (/auth/users), CORS
"""
import logging
import os
from typing import Annotated

import bcrypt
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import Settings, get_settings
from .deps import CurrentUser, current_user
from .rbac import Permission, permissions_for, require_permission
from .roles import Role
from .security import create_access_token, verify_password
from .users import UserStore, seed_demo_users

logger = logging.getLogger("auth")

# Used when the username does not exist, so a wrong username takes as long as a wrong password.
_DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt(rounds=12)).decode("ascii")


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=72)


API_PREFIX = "/api/v1"

# A reusable type: "a logged-in user whose role has manage_users".
AdminOnly = Annotated[CurrentUser, Depends(require_permission(Permission.MANAGE_USERS))]  # the "servers" base URL in F's OpenAPI file


class UserInfo(BaseModel):          # OpenAPI schema "User"
    username: str
    name: str
    role: str


class TokenResponse(BaseModel):     # OpenAPI schema "LoginResponse"
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserInfo


class MyPermissions(BaseModel):
    username: str
    role: str
    permissions: list[str]


class UserOut(BaseModel):
    username: str
    name: str
    role: str
    active: bool


class NewUser(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    name: str | None = Field(default=None, max_length=100)
    password: str = Field(min_length=10, max_length=72)
    role: Role


def create_app(store: UserStore | None = None) -> FastAPI:
    settings = get_settings()  # fails fast if JWT_SECRET is missing or too short
    if store is None:
        store = UserStore()
        seed_demo_users(store, settings.demo_password)

    app = FastAPI(title="Factory Eyes Auth Service", version="0.2.0")
    app.state.store = store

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

    @auth.post("/login", response_model=TokenResponse)
    def login(body: LoginRequest, request: Request,
              cfg: Annotated[Settings, Depends(get_settings)]) -> TokenResponse:
        user = request.app.state.store.get(body.username)
        # Always run one bcrypt check so response time does not reveal whether the username exists.
        password_ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
        if user is None or not user.active or not password_ok:
            logger.info("login failed for username=%r", body.username)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="Invalid username or password")
        token, expires_in = create_access_token(user.username, user.role, cfg, name=user.name)
        logger.info("login ok for username=%r role=%s", user.username, user.role.value)
        return TokenResponse(access_token=token, expires_in=expires_in,
                             user=UserInfo(username=user.username, name=user.name, role=user.role.value))

    @auth.get("/me", response_model=UserInfo)
    def me(user: Annotated[CurrentUser, Depends(current_user)]) -> UserInfo:
        return UserInfo(username=user.username, name=user.name, role=user.role.value)

    @auth.get("/permissions", response_model=MyPermissions)
    def my_permissions(user: Annotated[CurrentUser, Depends(current_user)]) -> MyPermissions:
        """The frontend uses this to decide which screens and buttons to show.
        The backend still checks every request; hiding a button is not security."""
        perms = sorted(p.value for p in permissions_for(user.role))
        return MyPermissions(username=user.username, role=user.role.value, permissions=perms)

    @auth.get("/users", response_model=list[UserOut])
    def list_users(request: Request, admin: AdminOnly) -> list[UserOut]:
        return [UserOut(username=u.username, name=u.name, role=u.role.value, active=u.active)
                for u in request.app.state.store.list_all()]

    @auth.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
    def create_user(body: NewUser, request: Request, admin: AdminOnly) -> UserOut:
        store: UserStore = request.app.state.store
        if store.get(body.username) is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")
        user = store.add(body.username, body.password, body.role, name=body.name)
        logger.info("admin=%r created user=%r role=%s", admin.username, user.username, user.role.value)
        return UserOut(username=user.username, name=user.name, role=user.role.value, active=user.active)

    app.include_router(auth)
    return app


app = create_app()
