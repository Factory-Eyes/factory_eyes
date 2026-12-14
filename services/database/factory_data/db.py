"""Database connection. The address comes from DATABASE_URL (in .env), never from code."""
from __future__ import annotations

import os
import pathlib
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

load_dotenv(pathlib.Path(__file__).resolve().parents[1] / ".env")


@cache
def get_engine(url: str | None = None) -> Engine:
    url = url or os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    return create_engine(url, pool_pre_ping=True)


@contextmanager
def session_scope(url: str | None = None) -> Iterator[Session]:
    """Open a session; commit if the block succeeds, roll back if it raises."""
    session = sessionmaker(get_engine(url), expire_on_commit=False)()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
