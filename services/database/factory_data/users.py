"""User accounts for the auth service. This module stores and reads; it never hashes or checks
passwords (that is the auth service's job), and it only ever sees password hashes."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from factory_data.models import AppUser

ROLES = ("operator", "engineer", "management", "admin")  # = OpenAPI Role enum


class UserExistsError(ValueError):
    pass


def get_user(s: Session, username: str) -> AppUser | None:
    return s.get(AppUser, username.lower())


def list_users(s: Session) -> list[AppUser]:
    return list(s.scalars(select(AppUser).order_by(AppUser.username)))


def add_user(s: Session, username: str, password_hash: str, role: str, active: bool = True,
             name: str | None = None) -> AppUser:
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}")
    if get_user(s, username) is not None:
        raise UserExistsError(username)
    user = AppUser(username=username.lower(), name=name or username, password_hash=password_hash,
                   role=role, active=active)
    s.add(user)
    s.flush()
    return user


def set_active(s: Session, username: str, active: bool) -> AppUser | None:
    user = get_user(s, username)
    if user is not None:
        user.active = active
    return user
