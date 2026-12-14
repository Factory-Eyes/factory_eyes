"""Where user accounts live.

Two stores with the same three methods (get, add, list_all):
- DbUserStore: the real one. Reads and writes the `users` table through B2's
  factory_data library (services/database). Used when DATABASE_URL is set.
- UserStore: in memory, for tests and for running the service without a database.

Only password hashes are ever stored. Hashing happens here, in the auth service;
factory_data only stores the hash.
"""
from dataclasses import dataclass
from typing import Protocol

from .roles import Role
from .security import hash_password


@dataclass(frozen=True)
class User:
    username: str
    name: str
    password_hash: str
    role: Role
    active: bool = True


class Store(Protocol):
    """What the API needs from a user store (both stores below fit)."""

    def get(self, username: str) -> User | None: ...
    def add(self, username: str, password: str, role: Role, active: bool = True,
            name: str | None = None) -> User: ...
    def list_all(self) -> list[User]: ...


class UserStore:
    """In-memory store: users disappear when the process stops."""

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


class DbUserStore:
    """Users in the database `users` table (B2's migration 0003), via factory_data."""

    def __init__(self, database_url: str) -> None:
        # Imported here so the service and its tests still run where factory_data is not installed.
        from factory_data import session_scope
        from factory_data import users as db_users

        self._session_scope = session_scope
        self._db = db_users
        self._url = database_url

    @staticmethod
    def _to_user(row) -> User:
        return User(username=row.username, name=row.name, password_hash=row.password_hash,
                    role=Role(row.role), active=row.active)

    def get(self, username: str) -> User | None:
        with self._session_scope(self._url) as s:
            row = self._db.get_user(s, username)
            return self._to_user(row) if row else None

    def add(self, username: str, password: str, role: Role, active: bool = True,
            name: str | None = None) -> User:
        with self._session_scope(self._url) as s:
            row = self._db.add_user(s, username, hash_password(password), role.value,
                                    active=active, name=name)
            return self._to_user(row)

    def list_all(self) -> list[User]:
        with self._session_scope(self._url) as s:
            return [self._to_user(r) for r in self._db.list_users(s)]


def make_store(database_url: str | None, demo_password: str | None) -> Store:
    """Database store when DATABASE_URL is set; otherwise an in-memory store with demo users."""
    if database_url:
        return DbUserStore(database_url)
    store = UserStore()
    seed_demo_users(store, demo_password)
    return store


DEMO_USERS = {
    "operator1": (Role.OPERATOR, "Operator One"),
    "engineer1": (Role.ENGINEER, "Engineer One"),
    "manager1": (Role.MANAGEMENT, "Manager One"),
    "admin1": (Role.ADMIN, "Admin One"),
}


def seed_demo_users(store: Store, password: str | None) -> tuple[list[str], list[str]]:
    """Create one user per role with AUTH_DEMO_PASSWORD (development and demos only).

    Safe to run again: users that already exist are skipped, never overwritten.
    Returns (created, skipped) usernames.
    """
    created: list[str] = []
    skipped: list[str] = []
    if not password:
        return created, skipped
    for username, (role, name) in DEMO_USERS.items():
        if store.get(username) is not None:
            skipped.append(username)
            continue
        store.add(username, password, role, name=name)
        created.append(username)
    return created, skipped
