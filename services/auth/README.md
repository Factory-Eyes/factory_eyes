# Auth service (part 1)

Owner: B1 (Mariam Mohamed). LLD section 8.2.

What it does now :
- `POST /api/auth/login` checks username and password and returns a signed JWT (HS256).
- Passwords are stored only as bcrypt hashes (cost 12).
- Tokens carry `sub`, `role`, `iss`, `aud`, `iat`, `nbf`, `exp`, `jti` and expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default 30).
- `GET /api/auth/me` is a protected route: it returns 401 for a missing, malformed, tampered, wrongly signed, `alg=none`, expired or unknown-role token.
- `GET /health` for the compose health check.

Coming in part 2 : RBAC middleware for the four roles, seeded users from the database, a dependency F can import into the API routes.

## Roles (from LLD 8.2)

| Role value in token | Role |
|---------------------|---|
| `operator`          | Operator |
| `maintenance_quality_engineer` | Maintenance/Quality Engineer |
| `plant_management`  | Plant Management |
| `admin`             | Admin |

## Configuration (environment variables)

| Variable | Required | Default | Meaning |
|----------|----------|---------|---------|
| `JWT_SECRET` | yes | none | Signing key, at least 32 characters. The service refuses to start without it. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | 30 | Token lifetime |
| `JWT_ISSUER` | no | factory-eyes-auth | `iss` claim |
| `JWT_AUDIENCE` | no | factory-eyes-api | `aud` claim |
| `AUTH_DEMO_PASSWORD` | no | none | Local only: creates operator1, engineer1, manager1, admin1 with this password |

See the root `.env.example`. Never commit a real `.env`.

## Run locally

```bash
cd services/auth
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -v
export JWT_SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
export AUTH_DEMO_PASSWORD='Demo-Pass-123'
uvicorn app.main:app --reload --port 8000
```

Docs UI: http://localhost:8000/docs

## Inputs and outputs

Request:
```json
POST /api/auth/login
{"username": "admin1", "password": "Demo-Pass-123"}
```
Response 200:
```json
{"access_token": "<JWT>", "token_type": "bearer", "expires_in": 1800, "role": "admin"}
```
Wrong username or password: 401 `{"detail": "Invalid username or password"}` (same message for both).
Bad or expired token on a protected route: 401 with `WWW-Authenticate: Bearer`.

## Known limits (to fix later)
- Users live in memory until B2's `factory_data` library has a users table.
- No rate limiting or account lockout yet (W11 hardening).
- No refresh tokens or logout/revocation list yet.
