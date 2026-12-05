from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from app.database import SessionLocal, add_missing_columns
from app.models import Team
from app.seed import DEFAULT_TEAMS, seed_teams
from tests.conftest import register, user_id_of

TEAMS = "/api/teams"

Headers = dict[str, str]
Client = TestClient


# --- small helpers so each test reads as one step ----------------------


def _team_id(client: Client, headers: Headers, name: str) -> int:
    teams = client.get(TEAMS, headers=headers).json()["data"]
    return int(next(t["id"] for t in teams if t["name"] == name))


def _add_team(client: Client, headers: Headers, name: str) -> int:
    res = client.post(TEAMS, json={"name": name}, headers=headers)
    assert res.status_code == 201
    return int(res.json()["data"]["id"])


def _patch(client: Client, headers: Headers, team_id: int, **body: Any) -> Any:
    return client.patch(f"{TEAMS}/{team_id}", json=body, headers=headers)


def _remove(client: Client, headers: Headers, team_id: int) -> Any:
    return client.delete(f"{TEAMS}/{team_id}", headers=headers)


def _assign(client: Client, headers: Headers, uid: int, ids: list[int]) -> Any:
    url = f"/api/users/{uid}/teams"
    return client.post(url, json={"team_ids": ids}, headers=headers)


def _unassign(client: Client, headers: Headers, uid: int, team_id: int) -> Any:
    return client.delete(f"/api/users/{uid}/teams/{team_id}", headers=headers)


def _user_teams(client: Client, headers: Headers | None, uid: int) -> Any:
    return client.get(f"/api/users/{uid}/teams", headers=headers)


def _names(res: Any) -> list[str]:
    return [t["name"] for t in res.json()["data"]["teams"]]


def _ids(client: Client, headers: Headers, *names: str) -> list[int]:
    return [_team_id(client, headers, n) for n in names]


ALL_FOUR = ("frontend", "backend", "marketing", "finance")


# --- seeded teams and listing -----------------------------------------


def test_four_teams_are_seeded_and_active(
    client: Client, user_headers: Headers
) -> None:
    res = client.get(TEAMS, headers=user_headers)

    assert res.status_code == 200
    teams = res.json()["data"]
    assert [t["name"] for t in teams] == list(ALL_FOUR)
    assert {t["status"] for t in teams} == {"active"}


def test_seed_does_not_run_on_a_non_empty_table(client: Client) -> None:
    with SessionLocal() as db:
        team = db.query(Team).filter_by(name="backend").one()
        team.name = "platform"
        db.commit()

        seed_teams(db)

        names = {t.name for t in db.query(Team).all()}
    assert names == {"frontend", "platform", "marketing", "finance"}
    assert len(DEFAULT_TEAMS) == 4


def test_listing_teams_requires_login(client: Client) -> None:
    assert client.get(TEAMS).status_code == 401


def test_list_teams_can_filter_by_status(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    _remove(client, admin_headers, _ids(client, admin_headers, "finance")[0])

    active = client.get(f"{TEAMS}?status=active", headers=user_headers)
    inactive = client.get(f"{TEAMS}?status=inactive", headers=user_headers)

    assert "finance" not in [t["name"] for t in active.json()["data"]]
    assert [t["name"] for t in inactive.json()["data"]] == ["finance"]


# --- add team ---------------------------------------------------------


def test_admin_can_add_team(client: Client, admin_headers: Headers) -> None:
    body = {"name": "  Legal ", "description": "Contracts"}

    res = client.post(TEAMS, json=body, headers=admin_headers)

    assert res.status_code == 201
    data = res.json()["data"]
    assert data["name"] == "legal"  # trimmed and lowercased
    assert data["description"] == "Contracts"
    assert data["status"] == "active"


def test_add_team_rejects_duplicate_name_ignoring_case(
    client: Client, admin_headers: Headers
) -> None:
    res = client.post(TEAMS, json={"name": "BACKEND"}, headers=admin_headers)

    assert res.status_code == 409
    assert res.json()["message"] == "Team name already in use"


def test_add_team_validates_input(
    client: Client, admin_headers: Headers
) -> None:
    for body in ({}, {"name": "a"}, {"name": " "}, {"name": "x" * 51}):
        res = client.post(TEAMS, json=body, headers=admin_headers)
        assert res.status_code == 422, body


def test_only_admin_can_add_update_or_remove_teams(
    client: Client, user_headers: Headers, support_headers: Headers
) -> None:
    for headers in (user_headers, support_headers):
        add = client.post(TEAMS, json={"name": "legal"}, headers=headers)
        assert add.status_code == 403
        assert _patch(client, headers, 1, name="xx").status_code == 403
        assert _remove(client, headers, 1).status_code == 403
    assert client.post(TEAMS, json={"name": "legal"}).status_code == 401


# --- update team ------------------------------------------------------


def test_admin_can_update_name_description_and_status(
    client: Client, admin_headers: Headers
) -> None:
    team_id = _ids(client, admin_headers, "marketing")[0]

    res = _patch(
        client,
        admin_headers,
        team_id,
        name="Growth",
        description="Acquisition",
        status="inactive",
    )

    assert res.status_code == 200
    assert res.json()["data"] == {
        "id": team_id,
        "name": "growth",
        "description": "Acquisition",
        "status": "inactive",
    }


def test_update_only_changes_the_fields_sent(
    client: Client, admin_headers: Headers
) -> None:
    team_id = _add_team(client, admin_headers, "legal")
    _patch(client, admin_headers, team_id, description="Contracts")

    res = _patch(client, admin_headers, team_id, status="inactive")

    data = res.json()["data"]
    assert data["name"] == "legal"
    assert data["description"] == "Contracts"
    assert data["status"] == "inactive"


def test_update_can_reactivate_and_clear_description(
    client: Client, admin_headers: Headers
) -> None:
    team_id = _add_team(client, admin_headers, "legal")
    _patch(client, admin_headers, team_id, description="x", status="inactive")

    res = _patch(
        client, admin_headers, team_id, description=None, status="active"
    )

    assert res.json()["data"]["description"] is None
    assert res.json()["data"]["status"] == "active"


def test_update_rejects_bad_bodies(
    client: Client, admin_headers: Headers
) -> None:
    backend = _ids(client, admin_headers, "backend")[0]

    assert _patch(client, admin_headers, backend).status_code == 422
    assert _patch(client, admin_headers, backend, name=None).status_code == 422
    assert (
        _patch(client, admin_headers, backend, status="gone").status_code == 422
    )


def test_update_name_conflicts_but_own_name_is_fine(
    client: Client, admin_headers: Headers
) -> None:
    backend = _ids(client, admin_headers, "backend")[0]

    clash = _patch(client, admin_headers, backend, name="Finance")
    same = _patch(client, admin_headers, backend, name="BACKEND")

    assert clash.status_code == 409
    assert same.status_code == 200


def test_update_unknown_team_returns_404(
    client: Client, admin_headers: Headers
) -> None:
    assert _patch(client, admin_headers, 9999, name="zz").status_code == 404


# --- remove team ------------------------------------------------------


def test_remove_team_makes_it_inactive_not_deleted(
    client: Client, admin_headers: Headers
) -> None:
    team_id = _ids(client, admin_headers, "finance")[0]

    res = _remove(client, admin_headers, team_id)

    assert res.status_code == 200
    assert res.json()["data"]["status"] == "inactive"
    listed = client.get(TEAMS, headers=admin_headers).json()["data"]
    assert [t["status"] for t in listed if t["id"] == team_id] == ["inactive"]
    assert _remove(client, admin_headers, team_id).status_code == 200


def test_remove_unknown_team_returns_404(
    client: Client, admin_headers: Headers
) -> None:
    assert _remove(client, admin_headers, 9999).status_code == 404


# --- assigning teams to users -----------------------------------------


def test_admin_assigns_teams_to_a_user(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    ids = _ids(client, admin_headers, "backend", "frontend")

    res = _assign(client, admin_headers, uid, ids)

    assert res.status_code == 200
    assert res.json()["data"]["user_id"] == uid
    assert _names(res) == ["backend", "frontend"]
    assert _names(_user_teams(client, user_headers, uid)) == [
        "backend",
        "frontend",
    ]


def test_assigning_twice_does_not_duplicate(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    backend = _ids(client, admin_headers, "backend")[0]

    _assign(client, admin_headers, uid, [backend, backend])
    res = _assign(client, admin_headers, uid, [backend])

    assert _names(res) == ["backend"]


def test_user_can_have_at_most_four_teams(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    four = _ids(client, admin_headers, *ALL_FOUR)
    fifth = _add_team(client, admin_headers, "legal")
    assert _assign(client, admin_headers, uid, four).status_code == 200

    res = _assign(client, admin_headers, uid, [fifth])

    assert res.status_code == 409
    assert "at most 4" in res.json()["message"]
    assert len(_names(_user_teams(client, user_headers, uid))) == 4


def test_over_limit_request_assigns_nothing(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    three = _ids(client, admin_headers, "frontend", "backend", "marketing")
    extra = [_add_team(client, admin_headers, n) for n in ("legal", "hr")]
    _assign(client, admin_headers, uid, three)

    res = _assign(client, admin_headers, uid, extra)  # 3 + 2 > 4

    assert res.status_code == 409
    assert len(_names(_user_teams(client, user_headers, uid))) == 3


def test_request_size_limits(client: Client, admin_headers: Headers) -> None:
    uid = user_id_of("admin@example.com")

    assert (
        _assign(client, admin_headers, uid, [1, 2, 3, 4, 5]).status_code == 422
    )
    assert _assign(client, admin_headers, uid, []).status_code == 422


def test_only_active_teams_can_be_assigned(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    finance = _ids(client, admin_headers, "finance")[0]
    _remove(client, admin_headers, finance)

    res = _assign(client, admin_headers, uid, [finance])

    assert res.status_code == 409
    assert "finance" in res.json()["message"]
    assert _names(_user_teams(client, user_headers, uid)) == []


def test_assign_unknown_team_or_user_returns_404(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    assert _assign(client, admin_headers, uid, [9999]).status_code == 404
    assert _assign(client, admin_headers, 9999, [1]).status_code == 404


def test_only_admin_can_assign_or_unassign(
    client: Client, user_headers: Headers, support_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    for headers in (user_headers, support_headers):
        assert _assign(client, headers, uid, [1]).status_code == 403
        assert _unassign(client, headers, uid, 1).status_code == 403
    anonymous = client.post(f"/api/users/{uid}/teams", json={"team_ids": [1]})
    assert anonymous.status_code == 401


# --- removing a team from a user --------------------------------------


def test_admin_removes_a_team_from_a_user(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    backend, frontend = _ids(client, admin_headers, "backend", "frontend")
    _assign(client, admin_headers, uid, [backend, frontend])

    res = _unassign(client, admin_headers, uid, backend)

    assert res.status_code == 200
    assert _names(res) == ["frontend"]
    again = _unassign(client, admin_headers, uid, backend)
    assert again.status_code == 404
    assert again.json()["message"] == "User is not in this team"


def test_unassign_from_unknown_user_returns_404(
    client: Client, admin_headers: Headers
) -> None:
    assert _unassign(client, admin_headers, 9999, 1).status_code == 404


def test_removing_a_team_frees_a_slot(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    four = _ids(client, admin_headers, *ALL_FOUR)
    fifth = _add_team(client, admin_headers, "legal")
    _assign(client, admin_headers, uid, four)
    _unassign(client, admin_headers, uid, four[0])

    res = _assign(client, admin_headers, uid, [fifth])

    assert res.status_code == 200


def test_deactivated_team_stays_on_user_and_can_be_removed(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    finance = _ids(client, admin_headers, "finance")[0]
    _assign(client, admin_headers, uid, [finance])
    _remove(client, admin_headers, finance)

    mine = _user_teams(client, user_headers, uid)
    removed = _unassign(client, admin_headers, uid, finance)

    assert mine.json()["data"]["teams"][0]["status"] == "inactive"
    assert removed.json()["data"]["teams"] == []


# --- viewing a user's teams -------------------------------------------


def test_users_can_only_view_their_own_teams(
    client: Client, user_headers: Headers, admin_headers: Headers
) -> None:
    other = register(client, "other@example.com")
    uid = user_id_of("user@example.com")

    assert _user_teams(client, other, uid).status_code == 403
    assert _user_teams(client, admin_headers, uid).status_code == 200
    assert _user_teams(client, admin_headers, 9999).status_code == 404
    assert _user_teams(client, None, uid).status_code == 401


def test_new_user_starts_with_no_teams(
    client: Client, user_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    res = _user_teams(client, user_headers, uid)

    assert res.json()["data"] == {"user_id": uid, "teams": []}


# --- upgrading an existing database -----------------------------------

OLD_USERS_TABLE = (
    "CREATE TABLE users (id INTEGER PRIMARY KEY, name VARCHAR(100), "
    "email VARCHAR(255), password_hash VARCHAR(255), role VARCHAR(20), "
    "is_available BOOLEAN, created_at DATETIME)"
)


def _columns(engine: Any) -> list[str]:
    return [c["name"] for c in inspect(engine).get_columns("users")]


@pytest.fixture
def old_database(tmp_path: Any) -> Any:
    """A users table created before the teams column existed."""
    engine = create_engine(f"sqlite:///{tmp_path}/old.db")
    with engine.begin() as conn:
        conn.execute(text(OLD_USERS_TABLE))
        conn.execute(text("INSERT INTO users (id, name) VALUES (1, 'a')"))
    yield engine
    engine.dispose()


def test_add_missing_columns_upgrades_an_existing_table(
    old_database: Any,
) -> None:
    assert "teams" not in _columns(old_database)

    add_missing_columns(old_database)

    assert "teams" in _columns(old_database)
    with old_database.connect() as conn:
        value = conn.execute(text("SELECT teams FROM users WHERE id = 1"))
        assert value.scalar() == "[]"


def test_add_missing_columns_is_safe_to_run_again(old_database: Any) -> None:
    add_missing_columns(old_database)
    add_missing_columns(old_database)

    assert _columns(old_database).count("teams") == 1
