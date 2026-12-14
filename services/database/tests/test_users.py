import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from factory_data import session_scope
from factory_data import users as u


@pytest.fixture
def db(migrated, test_url):
    with session_scope(test_url) as s:
        s.execute(text("TRUNCATE users"))
    return test_url


def test_add_get_list(db):
    with session_scope(db) as s:
        u.add_user(s, "Operator1", "hash-1", "operator", name="Operator One")
        u.add_user(s, "admin1", "hash-2", "admin")
    with session_scope(db) as s:
        assert u.get_user(s, "OPERATOR1").password_hash == "hash-1"   # usernames are case-insensitive
        assert u.get_user(s, "operator1").name == "Operator One"
        assert u.get_user(s, "admin1").name == "admin1"               # name defaults to the username
        assert [x.username for x in u.list_users(s)] == ["admin1", "operator1"]
        assert u.get_user(s, "nobody") is None


def test_duplicate_and_bad_role_rejected(db):
    with session_scope(db) as s:
        u.add_user(s, "eng1", "h", "engineer")
        with pytest.raises(u.UserExistsError):
            u.add_user(s, "ENG1", "h", "operator")
        with pytest.raises(ValueError):
            u.add_user(s, "x", "h", "superuser")


def test_database_enforces_role_list(db):
    with pytest.raises(IntegrityError), session_scope(db) as s:
        s.execute(text("INSERT INTO users (username, name, password_hash, role) VALUES ('y', 'Y', 'h', 'superuser')"))


def test_deactivate(db):
    with session_scope(db) as s:
        u.add_user(s, "op2", "h", "operator")
        u.set_active(s, "op2", False)
    with session_scope(db) as s:
        assert u.get_user(s, "op2").active is False
