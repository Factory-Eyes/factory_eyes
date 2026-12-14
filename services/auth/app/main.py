"""FastAPI app: POST /api/auth/login and GET /api/auth/me."""
import logging

import bcrypt
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from .config import Settings, get_settings
from .security import InvalidTokenError, create_access_token, decode_access_token, verify_password
from .users import UserStore, seed_demo_users

logger = logging.getLogger("auth")

# Used when the username does not exist, so a wrong username takes as long as a wrong password.
_DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt(rounds=12)).decode("ascii")


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=72)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str


class Me(BaseModel):
    username: str
    role: str


def create_app(store: UserStore | None = None) -> FastAPI:
    settings = get_settings()  # fails fast if JWT_SECRET is missing or too short
    if store is None:
        store = UserStore()
        seed_demo_users(store, settings.demo_password)

    app = FastAPI(title="Factory Eyes Auth Service", version="0.1.0")
    app.state.store = store
    bearer = HTTPBearer(auto_error=False)

    def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                     cfg: Settings = Depends(get_settings)) -> Me:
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
        return Me(username=claims["sub"], role=claims["role"])

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/api/auth/login", response_model=TokenResponse)
    def login(body: LoginRequest, request: Request, cfg: Settings = Depends(get_settings)) -> TokenResponse:
        user = request.app.state.store.get(body.username)
        # Always run one bcrypt check so response time does not reveal whether the username exists.
        password_ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
        if user is None or not user.active or not password_ok:
            logger.info("login failed for username=%r", body.username)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="Invalid username or password")
        token, expires_in = create_access_token(user.username, user.role, cfg)
        logger.info("login ok for username=%r role=%s", user.username, user.role.value)
        return TokenResponse(access_token=token, expires_in=expires_in, role=user.role.value)

    @app.get("/api/auth/me", response_model=Me)
    def me(user: Me = Depends(current_user)) -> Me:
        """Any protected route uses the same current_user dependency."""
        return user

    return app


app = create_app()
