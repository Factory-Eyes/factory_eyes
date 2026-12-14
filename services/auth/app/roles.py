"""The four roles from the RBAC table in LLD section 8.2.

The string values match the Role enum in F's OpenAPI file (docs/openapi).

Part 1 (W2) only puts the role inside the token. Part 2 (W3) adds the
middleware that allows or denies each request by role.
"""
from enum import Enum


class Role(str, Enum):
    OPERATOR = "operator"                       # live status, defects, alarms, basic OEE; acknowledge alerts
    ENGINEER = "engineer"            # sensors, defects, RUL, RCA, maintenance history; notes, close alerts
    MANAGEMENT = "management"                  # KPI, energy, OEE, reports, simulation results; run what-if
    ADMIN = "admin"                             # all functions; user/role management, configuration
