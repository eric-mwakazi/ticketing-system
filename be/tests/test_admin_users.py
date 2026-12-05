from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from tests.conftest import PASSWORD

USERS = "/api/users"

Headers = dict[str, str]


def _team_ids(client: TestClient, headers: Headers) -> dict[str, int]:
    teams = client.get("/api/teams", headers=headers).json()["data"]
    return {t["name"]: t["id"] for t in teams}


def _add(client: TestClient, headers: Headers | None, **body: Any) -> Any:
    payload = {
        "name": "New Person",
        "email": "new@example.com",
        "password": PASSWORD,
        **body,
    }
    return client.post(USERS, json=payload, headers=headers)


def test_admin_adds_a_person(
    client: TestClient, admin_headers: Headers
) -> None:
    res = _add(client, admin_headers)

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["name"] == "New Person"
    assert data["email"] == "new@example.com"
    assert data["role"] == "customer"  # the default
    assert data["teams"] == []
    assert "password" not in str(data)


def test_the_new_person_can_log_in_with_the_password_set(
    client: TestClient, admin_headers: Headers
) -> None:
    _add(client, admin_headers, password="a-fresh-password")

    login = client.post(
        "/api/auth/login",
        json={"email": "new@example.com", "password": "a-fresh-password"},
    )

    assert login.status_code == 200
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "new@example.com"))
        assert user is not None
        assert user.password_hash != "a-fresh-password"  # stored hashed


def test_email_is_lowercased_and_must_be_new(
    client: TestClient, admin_headers: Headers
) -> None:
    first = _add(client, admin_headers, email="Mixed@Example.COM")
    again = _add(client, admin_headers, email="mixed@example.com")

    assert first.json()["data"]["email"] == "mixed@example.com"
    assert again.status_code == 409
    assert again.json()["message"] == "Email already in use"


def test_admin_can_set_a_role_and_teams_when_adding(
    client: TestClient, admin_headers: Headers
) -> None:
    teams = _team_ids(client, admin_headers)
    client.post("/api/roles", json={"name": "reviewer"}, headers=admin_headers)

    res = _add(
        client,
        admin_headers,
        role="Reviewer",
        team_ids=[teams["backend"], teams["frontend"], teams["backend"]],
    )

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["role"] == "reviewer"
    assert [t["name"] for t in data["teams"]] == ["backend", "frontend"]


def test_a_person_added_with_a_team_can_be_assigned_tickets(
    client: TestClient, admin_headers: Headers
) -> None:
    teams = _team_ids(client, admin_headers)
    created = _add(
        client, admin_headers, role="support", team_ids=[teams["backend"]]
    )
    uid = created.json()["data"]["id"]
    ticket = client.post(
        "/api/tickets",
        json={"title": "t", "description": "d"},
        headers=admin_headers,
    ).json()["data"]["id"]

    res = client.patch(
        f"/api/tickets/{ticket}/assignment",
        json={"team_id": teams["backend"], "assigned_to_id": uid},
        headers=admin_headers,
    )

    assert res.status_code == 200


def test_unknown_or_inactive_role_is_refused(
    client: TestClient, admin_headers: Headers
) -> None:
    role = client.post(
        "/api/roles", json={"name": "retired"}, headers=admin_headers
    )
    client.patch(
        f"/api/roles/{role.json()['data']['id']}",
        json={"status": "inactive"},
        headers=admin_headers,
    )

    unknown = _add(client, admin_headers, role="boss")
    inactive = _add(client, admin_headers, role="retired")

    assert unknown.status_code == 422
    assert inactive.status_code == 409
    assert client.get(USERS, headers=admin_headers).json()["data"]["total"] == 1


def test_unknown_or_inactive_team_is_refused(
    client: TestClient, admin_headers: Headers
) -> None:
    teams = _team_ids(client, admin_headers)
    client.delete(f"/api/teams/{teams['finance']}", headers=admin_headers)

    unknown = _add(client, admin_headers, team_ids=[9999])
    inactive = _add(client, admin_headers, team_ids=[teams["finance"]])

    assert unknown.status_code == 404
    assert inactive.status_code == 409
    assert "finance" in inactive.json()["message"]


def test_a_refused_request_adds_nobody(
    client: TestClient, admin_headers: Headers
) -> None:
    _add(client, admin_headers, role="boss")
    _add(client, admin_headers, team_ids=[9999])

    total = client.get(USERS, headers=admin_headers).json()["data"]["total"]
    assert total == 1  # just the admin


@pytest.mark.parametrize(
    "body",
    [
        {"name": ""},
        {"name": "x" * 101},
        {"email": "not-an-email"},
        {"password": "short"},
        {"password": "a" * 73},
        {"team_ids": [1, 2, 3, 4, 5]},
        {"team_ids": ["a"]},
        {"role": ""},
    ],
)
def test_validation(
    client: TestClient, admin_headers: Headers, body: dict[str, Any]
) -> None:
    assert _add(client, admin_headers, **body).status_code == 422


def test_only_admins_can_add_people(
    client: TestClient, user_headers: Headers, support_headers: Headers
) -> None:
    assert _add(client, user_headers).status_code == 403
    assert _add(client, support_headers).status_code == 403
    assert _add(client, None).status_code == 401
