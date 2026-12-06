from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import update

from app.database import SessionLocal
from app.models import ApiKey, UserRole
from tests.conftest import register

PAYLOAD = {
    "status": "firing",
    "alerts": [
        {
            "status": "firing",
            "labels": {"alertname": "HighCpuUsage", "severity": "warning"},
            "annotations": {"summary": "CPU high", "description": "93%"},
            "startsAt": "2026-12-06T10:00:00.000Z",
            "endsAt": "0001-01-01T00:00:00Z",
            "fingerprint": "abc123",
        }
    ],
}
KEYS = "/api/alerts/keys"


def make_key(client: TestClient, admin: dict[str, str], **body: object) -> dict:
    res = client.post(
        KEYS,
        json={"name": "alertmanager", "expires_in": "day", **body},
        headers=admin,
    )
    assert res.status_code == 201, res.text
    return res.json()["data"]


def hook(client: TestClient, key: str | None) -> int:
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    return client.post(
        "/api/alerts/webhook", json=PAYLOAD, headers=headers
    ).status_code


def test_key_lifetimes(client: TestClient) -> None:
    admin = register(client, "admin@example.com", UserRole.ADMIN)
    for expires_in, days in (("day", 1), ("week", 7), ("month", 30)):
        data = make_key(client, admin, expires_in=expires_in)
        expires = datetime.fromisoformat(data["expires_at"])
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        left = expires - datetime.now(UTC)
        assert (
            timedelta(days=days) - timedelta(minutes=1)
            < left
            <= timedelta(days=days)
        )
        assert data["key"].startswith("tsk_")
        assert data["state"] == "active"


def test_custom_expiry_rules(client: TestClient) -> None:
    admin = register(client, "admin@example.com", UserRole.ADMIN)
    soon = (datetime.now(UTC) + timedelta(hours=3)).isoformat()
    assert make_key(client, admin, expires_in="custom", expires_at=soon)["id"]

    def create(**body: object) -> int:
        return client.post(
            KEYS, json={"name": "k", **body}, headers=admin
        ).status_code

    past = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    far = (datetime.now(UTC) + timedelta(days=400)).isoformat()
    assert create(expires_in="custom") == 422
    assert create(expires_in="custom", expires_at=past) == 422
    assert create(expires_in="custom", expires_at=far) == 422
    assert create(expires_in="year") == 422


def test_webhook_needs_a_valid_key(client: TestClient) -> None:
    admin = register(client, "admin@example.com", UserRole.ADMIN)
    key = make_key(client, admin)["key"]
    assert hook(client, None) == 401
    assert hook(client, "tsk_wrong") == 401
    assert hook(client, key) == 200

    alerts = client.get("/api/alerts", headers=admin).json()["data"]["alerts"]
    assert len(alerts) == 1
    assert alerts[0]["name"] == "HighCpuUsage"
    assert alerts[0]["ends_at"] is None

    listed = client.get(KEYS, headers=admin).json()["data"]["keys"]
    assert listed[0]["last_used_at"] is not None
    assert "key" not in listed[0]


def test_expired_and_revoked_keys_are_rejected(client: TestClient) -> None:
    admin = register(client, "admin@example.com", UserRole.ADMIN)
    expiring = make_key(client, admin)
    with SessionLocal() as db:
        db.execute(
            update(ApiKey)
            .where(ApiKey.id == expiring["id"])
            .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
        )
        db.commit()
    assert hook(client, expiring["key"]) == 401
    state = client.get(KEYS, headers=admin).json()["data"]["keys"][0]["state"]
    assert state == "expired"

    revoked = make_key(client, admin)
    assert hook(client, revoked["key"]) == 200
    res = client.delete(f"{KEYS}/{revoked['id']}", headers=admin)
    assert res.json()["data"]["state"] == "revoked"
    assert hook(client, revoked["key"]) == 401
    assert client.delete(f"{KEYS}/9999", headers=admin).status_code == 404


def test_alerts_and_keys_are_admin_only(client: TestClient) -> None:
    user = register(client, "user@example.com")
    for method, url in (
        ("get", "/api/alerts"),
        ("get", "/api/alerts/stream"),
        ("get", KEYS),
        ("post", KEYS),
        ("delete", f"{KEYS}/1"),
    ):
        assert getattr(client, method)(url, headers=user).status_code == 403
        assert getattr(client, method)(url).status_code == 401


def test_stream_helpers_return_new_events(client: TestClient) -> None:
    from app.api.alerts import _events_after, _latest_id, _sse

    admin = register(client, "admin@example.com", UserRole.ADMIN)
    key = make_key(client, admin)["key"]
    assert _latest_id() == 0
    assert hook(client, key) == 200
    events = _events_after(0)
    assert [e["name"] for e in events] == ["HighCpuUsage"]
    assert _events_after(events[0]["id"]) == []
    assert _sse("alert", events[0], 1).startswith("id: 1\nevent: alert\n")
