"""W3 done-when: the four roles are enforced. No/bad token -> 401, wrong role -> 403."""
import pytest

from app.rbac import ROLE_PERMISSIONS, Permission, has_permission
from app.roles import Role

from .conftest import bearer, make_token


def token_for(username):
    return make_token(username)


# ---------- the role matrix itself (LLD 8.2) ----------

def test_every_role_has_permissions():
    assert set(ROLE_PERMISSIONS) == set(Role)


def test_admin_has_every_permission():
    assert ROLE_PERMISSIONS[Role.ADMIN] == frozenset(Permission)


@pytest.mark.parametrize("role,allowed,denied", [
    (Role.OPERATOR,
     [Permission.VIEW_LIVE_STATUS, Permission.VIEW_DEFECTS, Permission.VIEW_ALARMS,
      Permission.VIEW_BASIC_OEE, Permission.ACKNOWLEDGE_ALERTS],
     [Permission.VIEW_RUL, Permission.VIEW_ENERGY, Permission.RUN_SIMULATIONS,
      Permission.ADD_MAINTENANCE_NOTES, Permission.MANAGE_USERS, Permission.USE_ASSISTANT,
      Permission.VIEW_AUDIT_LOG]),
    (Role.ENGINEER,
     [Permission.VIEW_SENSORS, Permission.VIEW_DEFECTS, Permission.VIEW_RUL, Permission.VIEW_RCA,
      Permission.VIEW_MAINTENANCE_HISTORY, Permission.ADD_MAINTENANCE_NOTES,
      Permission.CLOSE_MAINTENANCE_ALERTS, Permission.RUN_SIMULATIONS,
      Permission.VIEW_SIMULATION_RESULTS, Permission.USE_ASSISTANT],
     [Permission.VIEW_ENERGY, Permission.VIEW_KPIS, Permission.MANAGE_USERS,
      Permission.MANAGE_CONFIG, Permission.VIEW_AUDIT_LOG]),
    (Role.MANAGEMENT,
     [Permission.VIEW_KPIS, Permission.VIEW_ENERGY, Permission.VIEW_OEE, Permission.VIEW_REPORTS,
      Permission.VIEW_SIMULATION_RESULTS, Permission.RUN_SIMULATIONS, Permission.USE_ASSISTANT],
     [Permission.VIEW_SENSORS, Permission.ADD_MAINTENANCE_NOTES, Permission.MANAGE_USERS,
      Permission.VIEW_DEFECTS, Permission.VIEW_RCA, Permission.VIEW_MAINTENANCE_HISTORY,
      Permission.VIEW_AUDIT_LOG]),
])
def test_role_matrix(role, allowed, denied):
    for p in allowed:
        assert has_permission(role, p), f"{role.value} should have {p.value}"
    for p in denied:
        assert not has_permission(role, p), f"{role.value} should NOT have {p.value}"


# ---------- /api/v1/auth/permissions ----------

@pytest.mark.parametrize("username,role", [
    ("operator1", Role.OPERATOR), ("engineer1", Role.ENGINEER),
    ("manager1", Role.MANAGEMENT), ("admin1", Role.ADMIN),
])
def test_permissions_endpoint_matches_matrix(client, username, role):
    r = client.get("/api/v1/auth/permissions", headers=bearer(token_for(username)))
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == role.value
    assert set(body["permissions"]) == {p.value for p in ROLE_PERMISSIONS[role]}


def test_permissions_endpoint_needs_token(client):
    assert client.get("/api/v1/auth/permissions").status_code == 401


# ---------- 401 vs 403 on a protected route ----------

@pytest.fixture
def admin_client(verifier):
    """The app plus one test route that only admins may use (manage_users)."""
    from typing import Annotated

    from fastapi import Depends
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.rbac import require_permission

    app = create_app(verifier)

    @app.get("/test/admin-only")
    def admin_only(user: Annotated[object, Depends(require_permission(Permission.MANAGE_USERS))]):
        return {"ok": True}

    return TestClient(app)


def test_admin_allowed(admin_client):
    assert admin_client.get("/test/admin-only", headers=bearer(token_for("admin1"))).status_code == 200


@pytest.mark.parametrize("username", ["operator1", "engineer1", "manager1"])
def test_non_admin_gets_403(admin_client, username):
    r = admin_client.get("/test/admin-only", headers=bearer(token_for(username)))
    assert r.status_code == 403


def test_no_token_gets_401_not_403(admin_client):
    assert admin_client.get("/test/admin-only").status_code == 401


def test_403_message_names_the_role(admin_client):
    r = admin_client.get("/test/admin-only", headers=bearer(token_for("operator1")))
    assert r.json() == {"detail": "Not allowed for role operator"}


# ---------- frontend can call it (CORS) ----------

def test_cors_allows_frontend_origin(client):
    r = client.options("/api/v1/auth/me", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_blocks_unknown_origin(client):
    r = client.options("/api/v1/auth/me", headers={
        "Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers


# ---------- matches F's OpenAPI v0.3.0 ----------

OPENAPI_PERMISSIONS = {
    "view_live_status", "view_sensors", "view_defects", "view_alarms", "acknowledge_alerts",
    "view_basic_oee", "view_oee", "view_kpis", "view_energy", "view_reports", "view_rul", "view_rca",
    "view_maintenance_history", "add_maintenance_notes", "close_maintenance_alerts",
    "view_simulation_results", "run_simulations", "use_assistant", "view_audit_log",
    "manage_users", "manage_config",
}


def test_permission_names_match_openapi():
    assert {p.value for p in Permission} == OPENAPI_PERMISSIONS


# route -> (x-permission, x-roles) copied from OpenAPI v0.3.0
OPENAPI_ROUTES = {
    "/machines/{code}/status": (["view_live_status"], {"operator", "admin"}),
    "/machines/{code}/telemetry": (["view_sensors"], {"engineer", "admin"}),
    "/kpis": (["view_basic_oee", "view_oee"], {"operator", "management", "admin"}),
    "/downtime/summary": (["view_kpis"], {"management", "admin"}),
    "/energy": (["view_energy"], {"management", "admin"}),
    "/costs/summary": (["view_kpis"], {"management", "admin"}),
    "/defects": (["view_defects"], {"operator", "engineer", "admin"}),
    "/defects/summary": (["view_kpis", "view_rca"], {"engineer", "management", "admin"}),
    "/alerts": (["view_alarms"], {"operator", "engineer", "admin"}),
    "/recommendations": (["view_alarms"], {"operator", "engineer", "admin"}),
    "/recommendations/{id}/acknowledge": (["acknowledge_alerts"], {"operator", "engineer", "admin"}),
    "/health": (["view_rul"], {"engineer", "admin"}),
    "/root-causes": (["view_rca"], {"engineer", "admin"}),
    "/work-orders": (["view_maintenance_history"], {"engineer", "admin"}),
    "POST /whatif": (["run_simulations"], {"engineer", "management", "admin"}),
    "/whatif/{job_id}": (["view_simulation_results"], {"engineer", "management", "admin"}),
    "/assistant/ask": (["use_assistant"], {"engineer", "management", "admin"}),
    "/audit-log": (["view_audit_log"], {"admin"}),
    "/evaluation/results": (["view_reports"], {"management", "admin"}),
}


@pytest.mark.parametrize("route", sorted(OPENAPI_ROUTES))
def test_matrix_gives_exactly_the_openapi_roles(route):
    """For each route, the roles that hold ANY of its x-permission must equal its x-roles."""
    perms, roles = OPENAPI_ROUTES[route]
    allowed = {r.value for r in Role if any(has_permission(r, Permission(p)) for p in perms)}
    assert allowed == roles


def test_require_permission_any_one_is_enough(verifier):
    from typing import Annotated

    from fastapi import Depends
    from fastapi.testclient import TestClient

    from app.main import create_app
    from app.rbac import require_permission

    app = create_app(verifier)

    @app.get("/test/kpis")
    def kpis(user: Annotated[object, Depends(require_permission(Permission.VIEW_BASIC_OEE,
                                                                 Permission.VIEW_OEE))]):
        return {"ok": True}

    c = TestClient(app)
    assert c.get("/test/kpis", headers=bearer(token_for("operator1"))).status_code == 200   # has basic
    assert c.get("/test/kpis", headers=bearer(token_for("manager1"))).status_code == 200    # has oee
    assert c.get("/test/kpis", headers=bearer(token_for("engineer1"))).status_code == 403   # has neither
