import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.config import settings
from app.database import SessionLocal
from app.models import User, UserRole
from app.seed import seed_admin
from tests.conftest import PASSWORD, register, user_id_of

ROLES = "/api/roles"

Headers = dict[str, str]
Client = TestClient


def _set_role(
    client: Client, headers: Headers | None, uid: int, role: Any
) -> Any:
    return client.patch(
        f"/api/users/{uid}/role", json={"role": role}, headers=headers
    )


def _role_in_db(email: str) -> UserRole:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        return user.role


# --- listing roles ----------------------------------------------------


def test_admin_can_list_available_roles(
    client: Client, admin_headers: Headers
) -> None:
    res = client.get(ROLES, headers=admin_headers)

    assert res.status_code == 200
    roles = res.json()["data"]
    assert [r["name"] for r in roles] == ["customer", "support", "admin"]
    assert all(r["description"] for r in roles)


def test_only_admin_can_list_roles(
    client: Client, user_headers: Headers, support_headers: Headers
) -> None:
    assert client.get(ROLES, headers=user_headers).status_code == 403
    assert client.get(ROLES, headers=support_headers).status_code == 403
    assert client.get(ROLES).status_code == 401


def test_every_listed_role_can_be_assigned(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    names = [
        r["name"]
        for r in client.get(ROLES, headers=admin_headers).json()["data"]
    ]

    for name in names:
        assert _set_role(client, admin_headers, uid, name).status_code == 200


# --- updating a user's role -------------------------------------------


def test_admin_updates_a_users_role(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    res = _set_role(client, admin_headers, uid, "support")

    assert res.status_code == 200
    assert res.json()["data"] == {
        "id": uid,
        "name": "Test",
        "email": "user@example.com",
        "role": "support",
    }
    assert _role_in_db("user@example.com") == UserRole.SUPPORT


def test_role_change_takes_effect_without_logging_in_again(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    body = {"name": "legal"}
    assert (
        client.post("/api/teams", json=body, headers=user_headers).status_code
        == 403
    )

    _set_role(client, admin_headers, uid, "admin")
    promoted = client.post("/api/teams", json=body, headers=user_headers)
    _set_role(client, admin_headers, uid, "customer")
    demoted = client.post(
        "/api/teams", json={"name": "hr"}, headers=user_headers
    )

    assert promoted.status_code == 201
    assert demoted.status_code == 403


def test_setting_the_same_role_again_is_fine(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    res = _set_role(client, admin_headers, uid, "customer")

    assert res.status_code == 200


def test_invalid_role_is_rejected(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    for role in ("superuser", "ADMINISTRATOR", "", None, 1):
        res = _set_role(client, admin_headers, uid, role)
        assert res.status_code == 422, role
    missing = client.patch(
        f"/api/users/{uid}/role", json={}, headers=admin_headers
    )
    assert missing.status_code == 422
    assert _role_in_db("user@example.com") == UserRole.CUSTOMER


def test_update_role_of_unknown_user_returns_404(
    client: Client, admin_headers: Headers
) -> None:
    assert _set_role(client, admin_headers, 9999, "support").status_code == 404


def test_only_admin_can_update_roles(
    client: Client, user_headers: Headers, support_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    assert _set_role(client, user_headers, uid, "admin").status_code == 403
    assert _set_role(client, support_headers, uid, "admin").status_code == 403
    assert _set_role(client, None, uid, "admin").status_code == 401
    assert _role_in_db("user@example.com") == UserRole.CUSTOMER


def test_admin_cannot_change_their_own_role(
    client: Client, admin_headers: Headers
) -> None:
    uid = user_id_of("admin@example.com")

    res = _set_role(client, admin_headers, uid, "customer")

    assert res.status_code == 409
    assert res.json()["message"] == "You cannot change your own role"
    assert _role_in_db("admin@example.com") == UserRole.ADMIN


def test_another_admin_can_demote_an_admin(
    client: Client, admin_headers: Headers
) -> None:
    second = register(client, "second@example.com", UserRole.ADMIN)
    first_id = user_id_of("admin@example.com")

    res = _set_role(client, second, first_id, "support")

    assert res.status_code == 200
    assert _role_in_db("admin@example.com") == UserRole.SUPPORT


# --- default admin created on startup ---------------------------------


@pytest.fixture
def admin_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "admin_email", "Root@Example.com")
    monkeypatch.setattr(settings, "admin_password", "a-strong-password")
    monkeypatch.setattr(settings, "admin_name", "Root")


def _seed() -> None:
    with SessionLocal() as db:
        seed_admin(db)


def _user_count() -> int:
    with SessionLocal() as db:
        return int(db.scalar(select(func.count()).select_from(User)) or 0)


def test_default_admin_is_created_and_can_log_in(
    client: Client, admin_settings: None
) -> None:
    _seed()

    login = client.post(
        "/api/auth/login",
        json={"email": "root@example.com", "password": "a-strong-password"},
    )

    assert login.status_code == 200
    assert _role_in_db("root@example.com") == UserRole.ADMIN
    headers = {"skey": login.json()["data"]["idToken"]}
    assert client.get(ROLES, headers=headers).status_code == 200
    created = client.post("/api/teams", json={"name": "legal"}, headers=headers)
    assert created.status_code == 201


def test_default_admin_is_not_duplicated_or_reset(
    client: Client, admin_settings: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed()
    before = _user_count()
    monkeypatch.setattr(settings, "admin_password", "a-different-password")

    _seed()

    assert _user_count() == before
    old = client.post(
        "/api/auth/login",
        json={"email": "root@example.com", "password": "a-strong-password"},
    )
    assert old.status_code == 200  # password was not overwritten


def test_existing_user_with_admin_email_is_not_promoted(
    client: Client, admin_settings: None
) -> None:
    client.post(
        "/api/auth/signup",
        json={
            "name": "Squatter",
            "email": "root@example.com",
            "password": PASSWORD,
        },
    )

    _seed()

    assert _role_in_db("root@example.com") == UserRole.CUSTOMER
    login = client.post(
        "/api/auth/login",
        json={"email": "root@example.com", "password": "a-strong-password"},
    )
    assert login.status_code == 401


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("", "a-strong-password"),
        ("root@example.com", ""),
        ("not-an-email", "a-strong-password"),
        ("root@example.com", "short"),
        ("root@example.com", "x" * 73),
    ],
)
def test_no_admin_is_created_from_missing_or_invalid_settings(
    client: Client,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    email: str,
    password: str,
) -> None:
    monkeypatch.setattr(settings, "admin_email", email)
    monkeypatch.setattr(settings, "admin_password", password)

    with caplog.at_level(logging.WARNING):
        _seed()

    assert _user_count() == 0


def test_warns_when_there_is_no_admin_and_none_configured(
    client: Client, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        _seed()

    assert "No admin user exists" in caplog.text


def test_no_warning_when_an_admin_already_exists(
    client: Client, admin_headers: Headers, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        _seed()

    assert "No admin user exists" not in caplog.text


# --- listing users ----------------------------------------------------

USERS = "/api/users"


def _emails(res: Any) -> list[str]:
    return [u["email"] for u in res.json()["data"]["users"]]


def test_admin_can_list_users_with_ids_roles_and_teams(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    backend = client.get("/api/teams", headers=admin_headers).json()["data"][1]
    client.post(
        f"/api/users/{uid}/teams",
        json={"team_ids": [backend["id"]]},
        headers=admin_headers,
    )

    res = client.get(USERS, headers=admin_headers)

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["total"] == 2
    assert _emails(res) == ["user@example.com", "admin@example.com"]
    first = data["users"][0]
    assert first["id"] == uid
    assert first["role"] == "customer"
    assert first["teams"] == [backend]
    assert set(first) == {
        "id",
        "name",
        "email",
        "role",
        "is_available",
        "teams",
        "created_at",
    }


def test_user_list_never_exposes_password_hashes(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    res = client.get(USERS, headers=admin_headers)

    assert "password" not in res.text
    assert "$2b$" not in res.text


def test_only_admin_can_list_users(
    client: Client, user_headers: Headers, support_headers: Headers
) -> None:
    assert client.get(USERS, headers=user_headers).status_code == 403
    assert client.get(USERS, headers=support_headers).status_code == 403
    assert client.get(USERS).status_code == 401


def test_list_users_can_filter_by_role(
    client: Client,
    user_headers: Headers,
    support_headers: Headers,
    admin_headers: Headers,
) -> None:
    support = client.get(f"{USERS}?role=support", headers=admin_headers)
    admins = client.get(f"{USERS}?role=admin", headers=admin_headers)

    assert _emails(support) == ["support@example.com"]
    assert support.json()["data"]["total"] == 1
    assert _emails(admins) == ["admin@example.com"]
    assert (
        client.get(f"{USERS}?role=boss", headers=admin_headers).status_code
        == 422
    )


def test_list_users_is_paginated(
    client: Client,
    user_headers: Headers,
    other_headers: Headers,
    support_headers: Headers,
    admin_headers: Headers,
) -> None:
    page1 = client.get(f"{USERS}?limit=2", headers=admin_headers)
    page2 = client.get(f"{USERS}?limit=2&offset=2", headers=admin_headers)

    assert page1.json()["data"]["total"] == 4  # total ignores the page size
    assert _emails(page1) == ["user@example.com", "other@example.com"]
    assert _emails(page2) == ["support@example.com", "admin@example.com"]
    assert page2.json()["data"]["offset"] == 2


def test_list_users_rejects_bad_paging(
    client: Client, admin_headers: Headers
) -> None:
    for query in ("limit=0", "limit=201", "offset=-1", "limit=abc"):
        res = client.get(f"{USERS}?{query}", headers=admin_headers)
        assert res.status_code == 422, query
