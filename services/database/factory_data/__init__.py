"""factory_data: the Factory Eyes data-access library (B2, plan W2).

B1 and F use these functions instead of writing SQL. Example:

    from factory_data import session_scope, repositories as repo

    with session_scope() as s:
        machines = repo.list_machines(s)
        kpis = repo.shift_kpis(s, machine_code="<machine_code>")
"""
from factory_data.db import get_engine, session_scope

__all__ = ["get_engine", "session_scope"]
