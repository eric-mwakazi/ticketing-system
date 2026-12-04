from fastapi.testclient import TestClient


def test_healthz_returns_server_up(client: TestClient) -> None:
    res = client.get("/api/healthz")

    assert res.status_code == 200
    assert res.json() == {
        "code": 200,
        "status": "success",
        "message": "server up",
    }


def test_swagger_ui_is_served_at_root(client: TestClient) -> None:
    res = client.get("/")

    assert res.status_code == 200
    assert "swagger" in res.text.lower()


def test_unknown_route_uses_error_format(client: TestClient) -> None:
    res = client.get("/api/does-not-exist")

    assert res.status_code == 404
    assert res.json() == {
        "code": 404,
        "status": "error",
        "message": "Not Found",
    }
