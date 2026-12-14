"""Temporary in-memory user store.

Part 1 keeps users in memory so the service runs on its own. When B2's
data-access library (factory_data) is ready, replace UserStore with a
repository that reads the users table. Only password hashes are stored.
"""
from dataclasses import dataclass

from .roles import Role
from .security import hash_password


@dataclass(frozen=True)
class User:
    username: str
    name: str
    password_hash: str
    role: Role
    active: bool = True


class UserStore:
    def __init__(self) -> None:
        self._users: dict[str, User] = {}

    def add(self, username: str, password: str, role: Role, active: bool = True,
            name: str | None = None) -> User:
        user = User(username=username.lower(), name=name or username, password_hash=hash_password(password),
                    role=role, active=active)
        self._users[user.username] = user
        return user

    def get(self, username: str) -> User | None:
        return self._users.get(username.lower())

    def list_all(self) -> list[User]:
        return sorted(self._users.values(), key=lambda u: u.username)


DEMO_USERS = {
    "operator1": (Role.OPERATOR, "Operator One"),
    "engineer1": (Role.ENGINEER, "Engineer One"),
    "manager1": (Role.MANAGEMENT, "Manager One"),
    "admin1": (Role.ADMIN, "Admin One"),
}


def seed_demo_users(store: UserStore, password: str | None) -> None:
    """Seed one user per role, only when AUTH_DEMO_PASSWORD is set (local development and demos)."""
    if not password:
        return
    for username, (role, name) in DEMO_USERS.items():
        store.add(username, password, role, name=name)
