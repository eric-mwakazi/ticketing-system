import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text

from app.config import settings
from app.database import SessionLocal, add_missing_columns
from app.models import Role, RoleStatus, User, UserRole
from app.seed import seed_admin, seed_roles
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
        "status",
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


# --- adding and updating roles ----------------------------------------


def _add_role(client: Client, headers: Headers, name: str, **extra: Any) -> Any:
    return client.post(ROLES, json={"name": name, **extra}, headers=headers)


def _patch_role(
    client: Client, headers: Headers, role_id: int, **body: Any
) -> Any:
    return client.patch(f"{ROLES}/{role_id}", json=body, headers=headers)


def _role_id(client: Client, headers: Headers, name: str) -> int:
    roles = client.get(ROLES, headers=headers).json()["data"]
    return int(next(r["id"] for r in roles if r["name"] == name))


def test_built_in_roles_are_listed_as_system_roles(
    client: Client, admin_headers: Headers
) -> None:
    roles = client.get(ROLES, headers=admin_headers).json()["data"]

    assert [(r["name"], r["is_system"]) for r in roles] == [
        ("customer", True),
        ("support", True),
        ("admin", True),
    ]


def test_admin_can_add_a_role(client: Client, admin_headers: Headers) -> None:
    res = _add_role(client, admin_headers, "  Team-Lead ", description="Leads")

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["name"] == "team-lead"  # trimmed and lowercased
    assert data["description"] == "Leads"
    assert data["is_system"] is False
    listed = client.get(ROLES, headers=admin_headers).json()["data"]
    assert "team-lead" in [r["name"] for r in listed]


def test_add_role_rejects_names_already_in_use(
    client: Client, admin_headers: Headers
) -> None:
    _add_role(client, admin_headers, "reviewer")

    for name in ("reviewer", "REVIEWER", "admin", "Support", "customer"):
        res = _add_role(client, admin_headers, name)
        assert res.status_code == 409, name
        assert res.json()["message"] == "Role name already in use"


def test_add_role_validates_the_name(
    client: Client, admin_headers: Headers
) -> None:
    bad = ("", "a", "1abc", "has space", "bad!", "x" * 21, "-dash", " ")
    for name in bad:
        assert _add_role(client, admin_headers, name).status_code == 422, name
    assert client.post(ROLES, json={}, headers=admin_headers).status_code == 422


def test_only_admin_can_add_or_update_roles(
    client: Client, user_headers: Headers, support_headers: Headers
) -> None:
    for headers in (user_headers, support_headers):
        assert _add_role(client, headers, "intern").status_code == 403
        assert (
            _patch_role(client, headers, 1, description="x").status_code == 403
        )
    assert client.post(ROLES, json={"name": "intern"}).status_code == 401
    assert (
        client.patch(f"{ROLES}/1", json={"description": "x"}).status_code == 401
    )


def test_admin_can_update_a_roles_description(
    client: Client, admin_headers: Headers
) -> None:
    role_id = _add_role(client, admin_headers, "intern").json()["data"]["id"]

    res = _patch_role(client, admin_headers, role_id, description="Learning")

    assert res.status_code == 200
    assert res.json()["data"]["description"] == "Learning"
    assert res.json()["data"]["name"] == "intern"
    cleared = _patch_role(client, admin_headers, role_id, description=None)
    assert cleared.json()["data"]["description"] is None


def test_built_in_role_description_can_change_but_not_its_name(
    client: Client, admin_headers: Headers
) -> None:
    support = _role_id(client, admin_headers, "support")

    ok = _patch_role(client, admin_headers, support, description="Helpdesk")
    same = _patch_role(client, admin_headers, support, name="Support")
    renamed = _patch_role(client, admin_headers, support, name="helpdesk")

    assert ok.status_code == 200
    assert same.status_code == 200  # keeping its own name is fine
    assert renamed.status_code == 409
    assert renamed.json()["message"] == "Built-in roles cannot be renamed"
    assert _role_id(client, admin_headers, "support") == support


def test_renaming_a_role_moves_its_users_to_the_new_name(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    role_id = _add_role(client, admin_headers, "intern").json()["data"]["id"]
    _set_role(client, admin_headers, uid, "intern")

    res = _patch_role(client, admin_headers, role_id, name="Trainee")

    assert res.status_code == 200
    assert res.json()["data"]["name"] == "trainee"
    assert _role_in_db("user@example.com") == "trainee"
    found = client.get(f"{USERS}?role=trainee", headers=admin_headers)
    assert _emails(found) == ["user@example.com"]
    assert _set_role(client, admin_headers, uid, "intern").status_code == 422


def test_admin_can_delete_an_unused_role(
    client: Client, admin_headers: Headers
) -> None:
    role_id = _add_role(client, admin_headers, "intern").json()["data"]["id"]

    res = client.delete(f"{ROLES}/{role_id}", headers=admin_headers)

    assert res.status_code == 200
    assert res.json()["data"] == {"id": role_id}
    names = _role_names(client, admin_headers, "?status=all")
    assert "intern" not in names
    # The name is free again.
    assert _add_role(client, admin_headers, "intern").status_code == 201


def test_built_in_roles_cannot_be_deleted(
    client: Client, admin_headers: Headers
) -> None:
    support = _role_id(client, admin_headers, "support")

    res = client.delete(f"{ROLES}/{support}", headers=admin_headers)

    assert res.status_code == 409
    assert res.json()["message"] == "Built-in roles cannot be deleted"


def test_a_role_people_have_cannot_be_deleted(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    role_id = _add_role(client, admin_headers, "intern").json()["data"]["id"]
    _set_role(client, admin_headers, uid, "intern")

    res = client.delete(f"{ROLES}/{role_id}", headers=admin_headers)

    assert res.status_code == 409
    assert "1 person has this role" in res.json()["message"]
    assert _role_in_db("user@example.com") == "intern"

    _set_role(client, admin_headers, uid, "customer")
    again = client.delete(f"{ROLES}/{role_id}", headers=admin_headers)
    assert again.status_code == 200


def test_delete_unknown_role_returns_404(
    client: Client, admin_headers: Headers
) -> None:
    res = client.delete(f"{ROLES}/99999", headers=admin_headers)
    assert res.status_code == 404


def test_only_admin_can_delete_roles(
    client: Client, support_headers: Headers, admin_headers: Headers
) -> None:
    role_id = _add_role(client, admin_headers, "intern").json()["data"]["id"]

    assert client.delete(f"{ROLES}/{role_id}").status_code == 401
    res = client.delete(f"{ROLES}/{role_id}", headers=support_headers)
    assert res.status_code == 403


def test_rename_to_a_name_in_use_is_rejected(
    client: Client, admin_headers: Headers
) -> None:
    first = _add_role(client, admin_headers, "first").json()["data"]["id"]
    _add_role(client, admin_headers, "second")

    clash = _patch_role(client, admin_headers, first, name="SECOND")
    built_in = _patch_role(client, admin_headers, first, name="admin")

    assert clash.status_code == 409
    assert built_in.status_code == 409


def test_update_role_rejects_bad_bodies(
    client: Client, admin_headers: Headers
) -> None:
    role_id = _add_role(client, admin_headers, "intern").json()["data"]["id"]

    assert _patch_role(client, admin_headers, role_id).status_code == 422
    assert (
        _patch_role(client, admin_headers, role_id, name=None).status_code
        == 422
    )
    assert (
        _patch_role(client, admin_headers, role_id, name="no good").status_code
        == 422
    )
    assert (
        _patch_role(client, admin_headers, 9999, name="zz").status_code == 404
    )


# --- what a custom role can do ----------------------------------------


def test_custom_role_can_be_assigned_and_is_listed(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    _add_role(client, admin_headers, "reviewer")

    res = _set_role(client, admin_headers, uid, "Reviewer")

    assert res.status_code == 200
    assert res.json()["data"]["role"] == "reviewer"
    users = client.get(USERS, headers=admin_headers).json()["data"]["users"]
    assert [u["role"] for u in users if u["id"] == uid] == ["reviewer"]


def test_unknown_role_error_points_to_the_roles_list(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    res = _set_role(client, admin_headers, uid, "boss")

    assert res.status_code == 422
    assert "GET /api/roles" in res.json()["message"]


def test_custom_role_has_no_admin_powers(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    _add_role(client, admin_headers, "reviewer")
    _set_role(client, admin_headers, uid, "reviewer")

    assert client.get(ROLES, headers=user_headers).status_code == 403
    assert client.get(USERS, headers=user_headers).status_code == 403
    teams = client.post(
        "/api/teams", json={"name": "legal"}, headers=user_headers
    )
    assert teams.status_code == 403


def test_custom_role_cannot_open_other_peoples_files(
    client: Client,
    s3: Any,
    user_headers: Headers,
    other_headers: Headers,
    support_headers: Headers,
    admin_headers: Headers,
) -> None:
    upload = client.post(
        "/api/files/postfile",
        files={"file": ("a.png", b"data", "image/png")},
        headers=other_headers,
    )
    url = upload.json()["data"]["url"]
    uid = user_id_of("user@example.com")
    _add_role(client, admin_headers, "reviewer")
    _set_role(client, admin_headers, uid, "reviewer")
    sas = "/api/files/getsaskey"

    custom = client.post(sas, json={"url": url}, headers=user_headers)
    staff = client.post(sas, json={"url": url}, headers=support_headers)

    assert custom.status_code == 403  # a custom role is not staff
    assert staff.status_code == 200


# --- built-in roles in the database -----------------------------------


def test_old_uppercase_roles_are_converted_on_startup(
    client: Client, admin_headers: Headers
) -> None:
    with SessionLocal() as db:
        db.execute(text("UPDATE users SET role = 'ADMIN'"))
        db.commit()
        seed_roles(db)

    assert _role_in_db("admin@example.com") == "admin"
    assert client.get(ROLES, headers=admin_headers).status_code == 200


def test_a_missing_built_in_role_is_recreated(client: Client) -> None:
    with SessionLocal() as db:
        db.execute(text("DELETE FROM roles WHERE name = 'support'"))
        db.commit()

        seed_roles(db)

        names = [r.name for r in db.query(Role).order_by(Role.id)]
    assert sorted(names) == ["admin", "customer", "support"]


def test_seeding_roles_twice_does_not_duplicate(client: Client) -> None:
    with SessionLocal() as db:
        seed_roles(db)
        seed_roles(db)

        assert db.query(Role).count() == 3


# --- role status: only active roles are listed and assigned -----------


def _role_names(client: Client, headers: Headers, query: str = "") -> list[str]:
    res = client.get(f"{ROLES}{query}", headers=headers)
    assert res.status_code == 200
    return [r["name"] for r in res.json()["data"]]


def _new_role(client: Client, headers: Headers, name: str) -> int:
    return int(_add_role(client, headers, name).json()["data"]["id"])


def test_new_roles_start_active(client: Client, admin_headers: Headers) -> None:
    res = _add_role(client, admin_headers, "reviewer")

    assert res.json()["data"]["status"] == "active"
    roles = client.get(ROLES, headers=admin_headers).json()["data"]
    assert {r["status"] for r in roles} == {"active"}


def test_inactive_roles_are_not_listed_by_default(
    client: Client, admin_headers: Headers
) -> None:
    role_id = _new_role(client, admin_headers, "reviewer")
    _new_role(client, admin_headers, "intern")

    res = _patch_role(client, admin_headers, role_id, status="inactive")

    assert res.status_code == 200
    assert res.json()["data"]["status"] == "inactive"
    assert _role_names(client, admin_headers) == [
        "customer",
        "support",
        "admin",
        "intern",
    ]


def test_list_roles_can_show_inactive_or_all(
    client: Client, admin_headers: Headers
) -> None:
    role_id = _new_role(client, admin_headers, "reviewer")
    _patch_role(client, admin_headers, role_id, status="inactive")

    inactive = _role_names(client, admin_headers, "?status=inactive")
    active = _role_names(client, admin_headers, "?status=active")
    everything = _role_names(client, admin_headers, "?status=all")

    assert inactive == ["reviewer"]
    assert "reviewer" not in active
    assert everything == ["customer", "support", "admin", "reviewer"]
    bad = client.get(f"{ROLES}?status=gone", headers=admin_headers)
    assert bad.status_code == 422


def test_inactive_role_can_be_reactivated(
    client: Client, admin_headers: Headers
) -> None:
    role_id = _new_role(client, admin_headers, "reviewer")
    _patch_role(client, admin_headers, role_id, status="inactive")

    res = _patch_role(client, admin_headers, role_id, status="active")

    assert res.json()["data"]["status"] == "active"
    assert "reviewer" in _role_names(client, admin_headers)


def test_status_update_changes_only_the_status(
    client: Client, admin_headers: Headers
) -> None:
    role_id = _new_role(client, admin_headers, "reviewer")
    _patch_role(client, admin_headers, role_id, description="Reviews work")

    res = _patch_role(client, admin_headers, role_id, status="inactive")

    data = res.json()["data"]
    assert data["name"] == "reviewer"
    assert data["description"] == "Reviews work"


def test_update_role_rejects_bad_status(
    client: Client, admin_headers: Headers
) -> None:
    role_id = _new_role(client, admin_headers, "reviewer")

    assert (
        _patch_role(client, admin_headers, role_id, status="gone").status_code
        == 422
    )
    assert (
        _patch_role(client, admin_headers, role_id, status=None).status_code
        == 422
    )


def test_only_active_roles_can_be_assigned(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    role_id = _new_role(client, admin_headers, "reviewer")
    _patch_role(client, admin_headers, role_id, status="inactive")

    res = _set_role(client, admin_headers, uid, "reviewer")

    assert res.status_code == 409
    assert "reviewer" in res.json()["message"]
    assert _role_in_db("user@example.com") == "customer"
    _patch_role(client, admin_headers, role_id, status="active")
    assert _set_role(client, admin_headers, uid, "reviewer").status_code == 200


def test_user_keeps_a_role_that_is_deactivated_later(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    role_id = _new_role(client, admin_headers, "reviewer")
    _set_role(client, admin_headers, uid, "reviewer")

    _patch_role(client, admin_headers, role_id, status="inactive")

    assert _role_in_db("user@example.com") == "reviewer"
    found = client.get(f"{USERS}?role=reviewer", headers=admin_headers)
    assert _emails(found) == ["user@example.com"]
    # they can be moved to another role, but not "re-assigned" the dead one
    assert _set_role(client, admin_headers, uid, "reviewer").status_code == 409
    assert _set_role(client, admin_headers, uid, "support").status_code == 200


def test_deactivated_custom_role_still_has_only_customer_access(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    role_id = _new_role(client, admin_headers, "reviewer")
    _set_role(client, admin_headers, uid, "reviewer")
    _patch_role(client, admin_headers, role_id, status="inactive")

    assert client.get(ROLES, headers=user_headers).status_code == 403
    assert client.get("/api/teams", headers=user_headers).status_code == 200


@pytest.mark.parametrize("name", ["customer", "support", "admin"])
def test_built_in_roles_cannot_be_deactivated(
    client: Client, admin_headers: Headers, name: str
) -> None:
    role_id = _role_id(client, admin_headers, name)

    res = _patch_role(client, admin_headers, role_id, status="inactive")

    assert res.status_code == 409
    assert res.json()["message"] == "Built-in roles cannot be deactivated"
    assert name in _role_names(client, admin_headers)
    ok = _patch_role(client, admin_headers, role_id, status="active")
    assert ok.status_code == 200  # setting it active again is harmless


def test_startup_reactivates_an_inactive_built_in_role(
    client: Client, admin_headers: Headers
) -> None:
    with SessionLocal() as db:
        db.execute(text("UPDATE roles SET status = 'INACTIVE'"))
        db.commit()

        seed_roles(db)

        statuses = {r.name: r.status for r in db.query(Role)}
    assert set(statuses.values()) == {RoleStatus.ACTIVE}


def test_status_column_is_added_to_an_existing_roles_table(
    tmp_path: Any,
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path}/old.db")
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE roles (id INTEGER PRIMARY KEY, name VARCHAR(20), "
                "description VARCHAR(255), is_system BOOLEAN, "
                "created_at DATETIME, updated_at DATETIME)"
            )
        )
        conn.execute(
            text("INSERT INTO roles (id, name) VALUES (1, 'customer')")
        )

    add_missing_columns(engine)

    with engine.connect() as conn:
        status = conn.execute(text("SELECT status FROM roles WHERE id = 1"))
        assert status.scalar() == "ACTIVE"  # existing roles stay active
    engine.dispose()


# --- get user by email ------------------------------------------------

BY_EMAIL = "/api/users/getuserbyemail"


def _by_email(client: Client, headers: Headers | None, email: Any) -> Any:
    return client.post(BY_EMAIL, json={"email": email}, headers=headers)


def test_admin_can_get_a_user_by_email(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    backend = client.get("/api/teams", headers=admin_headers).json()["data"][1]
    client.post(
        f"/api/users/{uid}/teams",
        json={"team_ids": [backend["id"]]},
        headers=admin_headers,
    )

    res = _by_email(client, admin_headers, "user@example.com")

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["id"] == uid
    assert data["name"] == "Test"
    assert data["email"] == "user@example.com"
    assert data["role"] == "customer"
    assert data["teams"] == [backend]
    assert set(data) == {
        "id",
        "name",
        "email",
        "role",
        "is_available",
        "status",
        "teams",
        "created_at",
    }


def test_get_user_by_email_ignores_case_and_spaces(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    res = _by_email(client, admin_headers, "User@Example.COM")

    assert res.status_code == 200
    assert res.json()["data"]["email"] == "user@example.com"


def test_get_user_by_email_never_exposes_the_password_hash(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    res = _by_email(client, admin_headers, "user@example.com")

    assert "password" not in res.text
    assert "$2b$" not in res.text


def test_get_user_by_email_unknown_returns_404(
    client: Client, admin_headers: Headers
) -> None:
    res = _by_email(client, admin_headers, "nobody@example.com")

    assert res.status_code == 404
    assert res.json()["message"] == "User not found"


def test_get_user_by_email_needs_a_valid_json_email(
    client: Client, admin_headers: Headers
) -> None:
    for email in ("not-an-email", "", None, 5):
        res = _by_email(client, admin_headers, email)
        assert res.status_code == 422, email
    assert (
        client.post(BY_EMAIL, json={}, headers=admin_headers).status_code == 422
    )
    # the email is not accepted as a query parameter
    query = client.post(
        f"{BY_EMAIL}?email=user@example.com", headers=admin_headers
    )
    assert query.status_code == 422


def test_only_admin_can_get_a_user_by_email(
    client: Client, user_headers: Headers, support_headers: Headers
) -> None:
    assert (
        _by_email(client, user_headers, "user@example.com").status_code == 403
    )
    assert (
        _by_email(client, support_headers, "user@example.com").status_code
        == 403
    )
    assert _by_email(client, None, "user@example.com").status_code == 401
