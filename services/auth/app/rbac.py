"""Role-based access control (LLD section 8.2, auth part 2).

Every action in the system is a Permission. Each role gets a fixed set of
permissions (the role matrix). Routes say which permission opens them with
Depends(require_permission(...)), copied from the route's x-permission in
F's OpenAPI file (v0.3.0). If several are listed, ANY ONE is enough.
The check returns 403 if the user's role has none of them.
"""
from enum import Enum
from typing import Annotated

from fastapi import Depends, HTTPException, status

from .deps import CurrentUser, current_user
from .roles import Role


class Permission(str, Enum):
    # read
    VIEW_LIVE_STATUS = "view_live_status"
    VIEW_DEFECTS = "view_defects"
    VIEW_ALARMS = "view_alarms"
    VIEW_BASIC_OEE = "view_basic_oee"
    VIEW_SENSORS = "view_sensors"
    VIEW_RUL = "view_rul"
    VIEW_RCA = "view_rca"
    VIEW_MAINTENANCE_HISTORY = "view_maintenance_history"
    VIEW_KPIS = "view_kpis"
    VIEW_ENERGY = "view_energy"
    VIEW_OEE = "view_oee"
    VIEW_REPORTS = "view_reports"
    VIEW_SIMULATION_RESULTS = "view_simulation_results"
    # write / actions
    ACKNOWLEDGE_ALERTS = "acknowledge_alerts"
    ADD_MAINTENANCE_NOTES = "add_maintenance_notes"
    CLOSE_MAINTENANCE_ALERTS = "close_maintenance_alerts"
    RUN_SIMULATIONS = "run_simulations"
    USE_ASSISTANT = "use_assistant"
    VIEW_AUDIT_LOG = "view_audit_log"
    MANAGE_USERS = "manage_users"
    MANAGE_CONFIG = "manage_config"


P = Permission

# The role matrix: LLD 8.2, plus the team decisions in OpenAPI v0.3.0 (2026-12-14):
# engineer may run what-if and see its results, engineer and management may use the
# assistant, only admin sees the audit log. Change it here and nowhere else.
ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OPERATOR: frozenset({
        P.VIEW_LIVE_STATUS, P.VIEW_DEFECTS, P.VIEW_ALARMS, P.VIEW_BASIC_OEE,
        P.ACKNOWLEDGE_ALERTS,
    }),
    Role.ENGINEER: frozenset({
        P.VIEW_SENSORS, P.VIEW_DEFECTS, P.VIEW_RUL, P.VIEW_RCA, P.VIEW_MAINTENANCE_HISTORY,
        P.VIEW_ALARMS, P.ACKNOWLEDGE_ALERTS, P.ADD_MAINTENANCE_NOTES, P.CLOSE_MAINTENANCE_ALERTS,
        P.RUN_SIMULATIONS, P.VIEW_SIMULATION_RESULTS, P.USE_ASSISTANT,
    }),
    Role.MANAGEMENT: frozenset({
        P.VIEW_KPIS, P.VIEW_ENERGY, P.VIEW_OEE, P.VIEW_BASIC_OEE, P.VIEW_REPORTS,
        P.VIEW_SIMULATION_RESULTS, P.RUN_SIMULATIONS, P.USE_ASSISTANT,
    }),
    Role.ADMIN: frozenset(Permission),  # "all system functions"
}


def permissions_for(role: Role) -> frozenset[Permission]:
    return ROLE_PERMISSIONS[role]


def has_permission(role: Role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS[role]


def require_permission(*allowed: Permission):
    """Use on a route:
        user: Annotated[CurrentUser, Depends(require_permission(Permission.VIEW_BASIC_OEE, Permission.VIEW_OEE))]

    Pass the route's x-permission list. The user needs ANY ONE of them.
    No or bad token -> 401 (from current_user). Valid token, none of the permissions -> 403.
    """
    if not allowed:
        raise ValueError("require_permission needs at least one permission")

    def checker(user: Annotated[CurrentUser, Depends(current_user)]) -> CurrentUser:
        if not any(has_permission(user.role, p) for p in allowed):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail=f"Not allowed for role {user.role.value}")
        return user
    return checker
