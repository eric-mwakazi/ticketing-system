from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import RevokedToken, User, UserRole
from tests.conftest import PASSWORD

SIGNUP = "/api/auth/signup"
LOGIN = "/api/auth/login"
LOGOUT = "/api/auth/logout"


def _signup(client: TestClient, **overrides: str) -> Any:
    body = {"name": "Ann", "email": "ann@example.com", "password": PASSWORD}
    body.update(overrides)
    return client.post(SIGNUP, json=body)


def _login(client: TestClient, email: str = "ann@example.com") -> str:
    res = client.post(LOGIN, json={"email": email, "password": PASSWORD})
    return str(res.json()["data"]["idToken"])


# --- signup -----------------------------------------------------------


def test_signup_creates_customer(client: TestClient) -> None:
    res = _signup(client)

    assert res.status_code == 201
    body = res.json()
    assert body["code"] == 201
    assert body["status"] == "success"
    assert body["data"]["email"] == "ann@example.com"
    assert "password" not in body["data"]
    assert "password_hash" not in body["data"]
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "ann@example.com"))
        assert user is not None
        assert user.role == UserRole.CUSTOMER
        assert user.password_hash != PASSWORD


def test_signup_normalizes_email_to_lowercase(client: TestClient) -> None:
    res = _signup(client, email="Ann@Example.COM")

    assert res.json()["data"]["email"] == "ann@example.com"
    assert _login(client, "ann@example.com")


def test_signup_ignores_attempt_to_set_role(client: TestClient) -> None:
    client.post(
        SIGNUP,
        json={
            "name": "Eve",
            "email": "eve@example.com",
            "password": PASSWORD,
            "role": "admin",
        },
    )

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "eve@example.com"))
        assert user is not None
        assert user.role == UserRole.CUSTOMER


def test_signup_duplicate_email_returns_409(client: TestClient) -> None:
    _signup(client)

    res = _signup(client, email="ANN@example.com")

    assert res.status_code == 409
    assert res.json() == {
        "code": 409,
        "status": "error",
        "message": "Email already in use",
    }


def test_signup_validation_errors_list_fields(client: TestClient) -> None:
    res = client.post(
        SIGNUP, json={"name": "A", "email": "not-an-email", "password": "short"}
    )

    assert res.status_code == 422
    body = res.json()
    assert body["status"] == "error"
    assert body["message"] == "validation failed"
    fields = {e["field"] for e in body["data"]}
    assert {"email", "password"} <= fields


def test_signup_rejects_password_over_72_bytes(client: TestClient) -> None:
    res = _signup(client, password="a" * 73)

    assert res.status_code == 422


# --- login ------------------------------------------------------------


def test_login_returns_id_token(client: TestClient) -> None:
    _signup(client)

    res = client.post(
        LOGIN, json={"email": "ann@example.com", "password": PASSWORD}
    )

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "success"
    token = body["data"]["idToken"]
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    assert {"sub", "jti", "exp"} <= set(claims)


def test_login_wrong_password_returns_401(client: TestClient) -> None:
    _signup(client)

    res = client.post(
        LOGIN, json={"email": "ann@example.com", "password": "wrong-pass-1"}
    )

    assert res.status_code == 401
    assert res.json()["message"] == "Invalid email or password"


def test_login_unknown_email_gives_same_error(client: TestClient) -> None:
    res = client.post(
        LOGIN, json={"email": "nobody@example.com", "password": PASSWORD}
    )

    assert res.status_code == 401
    assert res.json()["message"] == "Invalid email or password"


def test_each_login_issues_a_distinct_token(client: TestClient) -> None:
    _signup(client)

    assert _login(client) != _login(client)


# --- logout -----------------------------------------------------------


def test_logout_without_skey_header_returns_401(client: TestClient) -> None:
    res = client.post(LOGOUT)

    assert res.status_code == 401
    assert res.json() == {
        "code": 401,
        "status": "error",
        "message": "Not authenticated",
    }


def test_logout_ignores_authorization_bearer_header(
    client: TestClient,
) -> None:
    _signup(client)
    token = _login(client)

    res = client.post(LOGOUT, headers={"Authorization": f"Bearer {token}"})

    assert res.status_code == 401


def test_logout_with_garbage_token_returns_401(client: TestClient) -> None:
    res = client.post(LOGOUT, headers={"skey": "garbage"})

    assert res.status_code == 401
    assert res.json()["message"] == "Invalid or expired token"


def test_logout_with_expired_token_returns_401(client: TestClient) -> None:
    _signup(client)
    expired = jwt.encode(
        {
            "sub": "1",
            "jti": "abc",
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )

    res = client.post(LOGOUT, headers={"skey": expired})

    assert res.status_code == 401


def test_logout_with_token_signed_by_other_key_returns_401(
    client: TestClient,
) -> None:
    forged = jwt.encode(
        {
            "sub": "1",
            "jti": "abc",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        "some-other-secret-that-is-long-enough-123",
        algorithm="HS256",
    )

    res = client.post(LOGOUT, headers={"skey": forged})

    assert res.status_code == 401


def test_logout_revokes_the_token(client: TestClient) -> None:
    _signup(client)
    token = _login(client)

    first = client.post(LOGOUT, headers={"skey": token})
    second = client.post(LOGOUT, headers={"skey": token})

    assert first.status_code == 200
    assert first.json()["message"] == "logged out"
    assert second.status_code == 401
    assert second.json()["message"] == "Token has been revoked"
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    with SessionLocal() as db:
        assert db.get(RevokedToken, claims["jti"]) is not None


def test_logout_only_revokes_that_token(client: TestClient) -> None:
    _signup(client)
    token_a = _login(client)
    token_b = _login(client)

    client.post(LOGOUT, headers={"skey": token_a})
    res = client.post(LOGOUT, headers={"skey": token_b})

    assert res.status_code == 200
