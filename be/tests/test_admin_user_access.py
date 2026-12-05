"""Admins reset passwords and disable or enable accounts."""

from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import PASSWORD, Desk, user_id_of
from tests.helpers import assign_ticket

Headers = dict[str, str]
NEW_PASSWORD = "brand-new-pass"


def _login(client: TestClient, email: str, password: str) -> Any:
    return client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )


def _reset(
    client: TestClient, headers: Headers | None, uid: int, password: Any
) -> Any:
    return client.patch(
        f"/api/users/{uid}/password",
        json={"password": password},
        headers=headers,
    )


def _set_status(
    client: TestClient, headers: Headers | None, uid: int, value: Any
) -> Any:
    return client.patch(
        f"/api/users/{uid}/status", json={"status": value}, headers=headers
    )


def _me(client: TestClient, headers: Headers) -> Any:
    return client.get("/api/auth/me", headers=headers)


# --- password reset ---------------------------------------------------


def test_admin_resets_a_password_and_the_new_one_works(
    client: TestClient, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    res = _reset(client, admin_headers, uid, NEW_PASSWORD)

    assert res.status_code == 200
    assert res.json()["data"] == {"id": uid}
    old = _login(client, "user@example.com", PASSWORD)
    assert old.status_code == 401
    assert _login(client, "user@example.com", NEW_PASSWORD).status_code == 200


def test_password_reset_ends_existing_sessions(
    client: TestClient, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    assert _me(client, user_headers).status_code == 200

    _reset(client, admin_headers, uid, NEW_PASSWORD)

    res = _me(client, user_headers)
    assert res.status_code == 401
    assert "log in again" in res.json()["message"]
    token = _login(client, "user@example.com", NEW_PASSWORD).json()["data"]
    assert _me(client, {"skey": token["idToken"]}).status_code == 200


def test_password_reset_uses_the_signup_rules(
    client: TestClient, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    assert _reset(client, admin_headers, uid, "short").status_code == 422
    assert _reset(client, admin_headers, uid, "x" * 73).status_code == 422
    assert _reset(client, admin_headers, uid, None).status_code == 422
    # Nothing changed.
    assert _login(client, "user@example.com", PASSWORD).status_code == 200


def test_only_admin_can_reset_passwords(
    client: TestClient,
    user_headers: Headers,
    support_headers: Headers,
    admin_headers: Headers,
) -> None:
    uid = user_id_of("user@example.com")

    assert _reset(client, None, uid, NEW_PASSWORD).status_code == 401
    res = _reset(client, support_headers, uid, NEW_PASSWORD)
    assert res.status_code == 403
    assert _reset(client, admin_headers, 99999, NEW_PASSWORD).status_code == 404


# --- disabling and enabling -------------------------------------------


def test_disabled_user_cannot_log_in_and_sessions_end(
    client: TestClient, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    res = _set_status(client, admin_headers, uid, "disabled")

    assert res.status_code == 200
    assert res.json()["data"] == {"id": uid, "status": "disabled"}
    assert _me(client, user_headers).status_code == 401
    login = _login(client, "user@example.com", PASSWORD)
    assert login.status_code == 403
    assert "disabled" in login.json()["message"]


def test_wrong_password_on_a_disabled_account_is_a_plain_401(
    client: TestClient, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    _set_status(client, admin_headers, uid, "disabled")

    res = _login(client, "user@example.com", "not-the-password")

    assert res.status_code == 401
    assert res.json()["message"] == "Invalid email or password"


def test_enabled_again_user_can_log_in_but_old_sessions_stay_ended(
    client: TestClient, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    _set_status(client, admin_headers, uid, "disabled")

    res = _set_status(client, admin_headers, uid, "active")

    assert res.status_code == 200
    assert _me(client, user_headers).status_code == 401
    assert _login(client, "user@example.com", PASSWORD).status_code == 200


def test_user_list_shows_the_status(
    client: TestClient, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")
    _set_status(client, admin_headers, uid, "disabled")

    users = client.get("/api/users", headers=admin_headers).json()["data"]
    by_email = {u["email"]: u["status"] for u in users["users"]}

    assert by_email["user@example.com"] == "disabled"
    assert by_email["admin@example.com"] == "active"


def test_admin_cannot_disable_themselves(
    client: TestClient, admin_headers: Headers
) -> None:
    uid = user_id_of("admin@example.com")

    res = _set_status(client, admin_headers, uid, "disabled")

    assert res.status_code == 409
    assert _me(client, admin_headers).status_code == 200


def test_status_must_be_active_or_disabled(
    client: TestClient, user_headers: Headers, admin_headers: Headers
) -> None:
    uid = user_id_of("user@example.com")

    for bad in ("inactive", "", None, True):
        res = _set_status(client, admin_headers, uid, bad)
        assert res.status_code == 422, bad


def test_only_admin_can_change_status(
    client: TestClient,
    user_headers: Headers,
    support_headers: Headers,
    admin_headers: Headers,
) -> None:
    uid = user_id_of("user@example.com")

    assert _set_status(client, None, uid, "disabled").status_code == 401
    res = _set_status(client, support_headers, uid, "disabled")
    assert res.status_code == 403
    missing = _set_status(client, admin_headers, 99999, "disabled")
    assert missing.status_code == 404


def test_disabled_user_cannot_be_assigned_tickets(desk: Desk) -> None:
    ticket_id = desk.ticket()
    _set_status(desk.client, desk.admin, desk.assignee_id, "disabled")

    res = assign_ticket(
        desk.client, desk.admin, ticket_id, desk.team_id, desk.assignee_id
    )

    assert res.status_code == 409
    assert "disabled" in res.json()["message"]
