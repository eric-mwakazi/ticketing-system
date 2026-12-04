import re
from typing import Any

import requests
from fastapi.testclient import TestClient

from app import storage
from app.config import settings
from tests.conftest import BUCKET

UPLOAD = "/api/files/postfile"
SAS = "/api/files/getsaskey"

Headers = dict[str, str]


def _upload(
    client: TestClient,
    headers: Headers | None,
    name: str = "photo.png",
    content_type: str = "image/png",
    data: bytes = b"file-bytes",
) -> Any:
    return client.post(
        UPLOAD, files={"file": (name, data, content_type)}, headers=headers
    )


# --- upload -----------------------------------------------------------


def test_upload_requires_auth(client: TestClient, s3: Any) -> None:
    res = _upload(client, None)

    assert res.status_code == 401


def test_upload_stores_object_and_returns_url(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    res = _upload(client, user_headers, data=b"hello")

    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "success"
    assert body["message"] == "file uploaded"
    data = body["data"]
    assert data["contentType"] == "image/png"
    assert data["size"] == 5
    pattern = rf"^https://{BUCKET}\.s3\.eu-west-1\.amazonaws\.com/1/[0-9a-f]{{32}}\.png$"
    assert re.match(pattern, data["url"])
    key = data["url"].split(".amazonaws.com/")[1]
    stored = s3.get_object(Bucket=BUCKET, Key=key)
    assert stored["Body"].read() == b"hello"
    assert stored["ContentType"] == "image/png"


def test_upload_never_reuses_a_key(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    first = _upload(client, user_headers).json()["data"]["url"]
    second = _upload(client, user_headers).json()["data"]["url"]

    assert first != second


def test_upload_accepts_all_allowed_types(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    for ext, content_type in storage.ALLOWED_TYPES.items():
        res = _upload(client, user_headers, f"file{ext}", content_type)
        assert res.status_code == 201, ext


def test_upload_is_case_insensitive_on_extension(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    res = _upload(client, user_headers, "PHOTO.PNG")

    assert res.status_code == 201


def test_upload_rejects_unsupported_extension(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    res = _upload(client, user_headers, "run.exe", "application/octet-stream")

    assert res.status_code == 415
    assert res.json()["status"] == "error"


def test_upload_rejects_content_type_mismatch(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    res = _upload(client, user_headers, "photo.png", "application/pdf")

    assert res.status_code == 415


def test_upload_rejects_file_without_extension(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    res = _upload(client, user_headers, "photo", "image/png")

    assert res.status_code == 415


def test_upload_rejects_empty_file(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    res = _upload(client, user_headers, data=b"")

    assert res.status_code == 400
    assert res.json()["message"] == "File is empty"


def test_upload_rejects_oversized_file(
    client: TestClient,
    s3: Any,
    user_headers: Headers,
    monkeypatch: Any,
) -> None:
    monkeypatch.setattr(settings, "max_upload_mb", 0)

    res = _upload(client, user_headers, data=b"x")

    assert res.status_code == 413


def test_upload_without_file_field_returns_422(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    res = client.post(UPLOAD, headers=user_headers)

    assert res.status_code == 422
    assert res.json()["status"] == "error"


def test_upload_returns_503_when_storage_not_configured(
    client: TestClient, user_headers: Headers
) -> None:
    res = _upload(client, user_headers)

    assert res.status_code == 503
    assert "S3_BUCKET" in res.json()["message"]
    assert client.get("/api/healthz").status_code == 200  # server still up


def test_upload_returns_502_when_bucket_is_missing(
    client: TestClient, s3: Any, user_headers: Headers, monkeypatch: Any
) -> None:
    monkeypatch.setenv("S3_BUCKET", "bucket-that-does-not-exist")

    res = _upload(client, user_headers)

    assert res.status_code == 502
    assert res.json()["message"] == "File storage error"


# --- presigned URL (getsaskey) ----------------------------------------


def _uploaded_url(client: TestClient, headers: Headers) -> str:
    return str(_upload(client, headers).json()["data"]["url"])


def test_sas_requires_auth(client: TestClient, s3: Any) -> None:
    res = client.post(SAS, json={"url": "x"})

    assert res.status_code == 401


def test_sas_returns_url_that_opens_the_file(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    url = _uploaded_url(client, user_headers)

    res = client.post(SAS, json={"url": url}, headers=user_headers)

    assert res.status_code == 200
    data = res.json()["data"]
    assert set(data) == {"sasUrl", "expiresAt"}
    assert "X-Amz-Signature" in data["sasUrl"]
    assert "X-Amz-Expires=900" in data["sasUrl"]  # default 15 minutes
    assert requests.get(data["sasUrl"], timeout=10).content == b"file-bytes"


def test_sas_expiry_follows_setting(
    client: TestClient, s3: Any, user_headers: Headers, monkeypatch: Any
) -> None:
    monkeypatch.setenv("S3_PRESIGN_EXPIRE_MINUTES", "5")
    url = _uploaded_url(client, user_headers)

    res = client.post(SAS, json={"url": url}, headers=user_headers)

    assert "X-Amz-Expires=300" in res.json()["data"]["sasUrl"]


def test_sas_accepts_url_with_existing_query_string(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    url = _uploaded_url(client, user_headers) + "?X-Amz-Signature=old"

    res = client.post(SAS, json={"url": url}, headers=user_headers)

    assert res.status_code == 200


def test_customer_cannot_get_url_for_another_users_file(
    client: TestClient,
    s3: Any,
    user_headers: Headers,
    other_headers: Headers,
) -> None:
    url = _uploaded_url(client, user_headers)

    res = client.post(SAS, json={"url": url}, headers=other_headers)

    assert res.status_code == 403
    assert res.json()["message"] == "Access denied"


def test_support_user_can_get_url_for_any_file(
    client: TestClient,
    s3: Any,
    user_headers: Headers,
    support_headers: Headers,
) -> None:
    url = _uploaded_url(client, user_headers)

    res = client.post(SAS, json={"url": url}, headers=support_headers)

    assert res.status_code == 200


def test_sas_rejects_url_outside_our_bucket(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    for url in (
        "https://evil.example.com/1/photo.png",
        "https://other-bucket.s3.eu-west-1.amazonaws.com/1/photo.png",
        "not a url",
    ):
        res = client.post(SAS, json={"url": url}, headers=user_headers)
        assert res.status_code == 400, url
        assert res.json()["message"] == "Invalid file URL"


def test_sas_rejects_path_traversal(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    url = f"https://{BUCKET}.s3.eu-west-1.amazonaws.com/1/../2/secret.png"

    res = client.post(SAS, json={"url": url}, headers=user_headers)

    assert res.status_code == 400


def test_sas_rejects_bucket_root_url(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    url = f"https://{BUCKET}.s3.eu-west-1.amazonaws.com/"

    res = client.post(SAS, json={"url": url}, headers=user_headers)

    assert res.status_code == 400


def test_sas_requires_url_parameter(
    client: TestClient, s3: Any, user_headers: Headers
) -> None:
    res = client.post(SAS, json={}, headers=user_headers)

    assert res.status_code == 422


def test_sas_returns_503_when_storage_not_configured(
    client: TestClient, user_headers: Headers
) -> None:
    res = client.post(
        SAS,
        json={"url": "https://b.s3.eu-west-1.amazonaws.com/1/a.png"},
        headers=user_headers,
    )

    assert res.status_code == 503
    assert client.get("/api/healthz").status_code == 200
