"""The four roles from the RBAC table in LLD section 8.2. They are realm roles in Keycloak.

The string values match the Role enum in F's OpenAPI file (docs/openapi).

Keycloak puts the user's roles in the token (realm_access.roles);
app/rbac.py decides what each role may do.
"""
from enum import Enum


class Role(str, Enum):
    OPERATOR = "operator"                       # live status, defects, alarms, basic OEE; acknowledge alerts
    ENGINEER = "engineer"            # sensors, defects, RUL, RCA, maintenance history; notes, close alerts
    MANAGEMENT = "management"                  # KPI, energy, OEE, reports, simulation results; run what-if
    ADMIN = "admin"                             # all functions; user/role management, configuration
