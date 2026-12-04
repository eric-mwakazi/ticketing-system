"""Settings lookup: Parameter Store, then environment, then defaults."""

from typing import Any

import boto3
import pytest
from moto import mock_aws

from app import storage

REGION = "eu-west-1"


@pytest.fixture
def aws() -> Any:
    with mock_aws():
        yield


def _put(name: str, value: str, kind: str = "String") -> None:
    boto3.client("ssm", region_name=REGION).put_parameter(
        Name=name, Value=value, Type=kind
    )


def test_config_from_environment(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.setenv("S3_BUCKET", "env-bucket")
    monkeypatch.setenv("S3_REGION", "eu-west-1")

    cfg = storage._config()

    assert cfg.bucket == "env-bucket"
    assert cfg.presign_expire_minutes == 15  # default
    assert cfg.url_prefix == "https://env-bucket.s3.eu-west-1.amazonaws.com/"


def test_region_falls_back_to_aws_default_region(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.setenv("S3_BUCKET", "b")

    cfg = storage._config()  # AWS_DEFAULT_REGION=eu-west-1 from conftest

    assert cfg.url_prefix == "https://b.s3.eu-west-1.amazonaws.com/"


def test_config_from_parameter_store(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.setenv("SSM_PARAMETER_PREFIX", "/ticketing/")
    _put("/ticketing/S3_BUCKET", "ssm-bucket", "SecureString")
    _put("/ticketing/S3_REGION", "eu-west-1")
    _put("/ticketing/S3_PRESIGN_EXPIRE_MINUTES", "7")

    cfg = storage._config()

    assert cfg.bucket == "ssm-bucket"
    assert cfg.presign_expire_minutes == 7


def test_prefix_without_trailing_slash_works(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.setenv("SSM_PARAMETER_PREFIX", "/ticketing")
    _put("/ticketing/S3_BUCKET", "ssm-bucket")

    assert storage._config().bucket == "ssm-bucket"


def test_parameter_store_wins_over_environment(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.setenv("SSM_PARAMETER_PREFIX", "/ticketing/")
    monkeypatch.setenv("S3_BUCKET", "env-bucket")
    monkeypatch.setenv("S3_PRESIGN_EXPIRE_MINUTES", "30")
    _put("/ticketing/S3_BUCKET", "ssm-bucket")

    cfg = storage._config()

    assert cfg.bucket == "ssm-bucket"
    assert cfg.presign_expire_minutes == 30  # not in SSM, so env is used


def test_environment_used_when_parameter_store_has_nothing(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.setenv("SSM_PARAMETER_PREFIX", "/missing/")
    monkeypatch.setenv("S3_BUCKET", "env-bucket")

    assert storage._config().bucket == "env-bucket"


def test_parameter_store_failure_falls_back_to_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Parameter Store is unreachable: settings still load from the environment.
    monkeypatch.setenv("SSM_PARAMETER_PREFIX", "/ticketing/")
    monkeypatch.setenv("S3_BUCKET", "env-bucket")
    monkeypatch.setenv("S3_REGION", "eu-west-1")

    real = boto3.client
    calls: list[str] = []

    def selective(service: str, *args: Any, **kwargs: Any) -> Any:
        calls.append(service)
        if service == "ssm":
            raise storage.BotoCoreError()
        return real(service, *args, **kwargs)

    monkeypatch.setattr(storage.boto3, "client", selective)

    cfg = storage._config()

    assert cfg.bucket == "env-bucket"
    assert calls[0] == "ssm"


def test_missing_bucket_raises_naming_the_setting(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    with pytest.raises(storage.StorageNotConfiguredError) as exc:
        storage._config()

    assert "S3_BUCKET" in str(exc.value)


def test_missing_region_raises_when_no_fallback(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.delenv("AWS_DEFAULT_REGION")
    monkeypatch.setenv("S3_BUCKET", "b")

    with pytest.raises(storage.StorageNotConfiguredError) as exc:
        storage._config()

    assert "S3_REGION" in str(exc.value)


def test_invalid_expiry_raises(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.setenv("S3_BUCKET", "b")
    monkeypatch.setenv("S3_PRESIGN_EXPIRE_MINUTES", "soon")

    with pytest.raises(storage.StorageNotConfiguredError):
        storage._config()


def test_failed_load_is_not_cached(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    with pytest.raises(storage.StorageNotConfiguredError):
        storage._config()

    monkeypatch.setenv("S3_BUCKET", "later-bucket")

    assert storage._config().bucket == "later-bucket"


def test_successful_load_is_cached(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.setenv("S3_BUCKET", "first")
    first = storage._config()

    monkeypatch.setenv("S3_BUCKET", "second")

    assert storage._config() is first


def test_custom_endpoint_uses_path_style_urls(
    monkeypatch: pytest.MonkeyPatch, aws: Any
) -> None:
    monkeypatch.setenv("S3_BUCKET", "b")
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://localhost:9000/")

    assert storage._config().url_prefix == "http://localhost:9000/b/"


def test_key_from_url(monkeypatch: pytest.MonkeyPatch, aws: Any) -> None:
    monkeypatch.setenv("S3_BUCKET", "b")
    prefix = "https://b.s3.eu-west-1.amazonaws.com/"

    assert storage.key_from_url(prefix + "1/a.png") == "1/a.png"
    assert storage.key_from_url(prefix + "1/a.png?sig=1") == "1/a.png"
    assert storage.key_from_url(prefix + "1/a%20b.png") == "1/a b.png"
    assert storage.key_from_url(prefix) is None
    assert storage.key_from_url(prefix + "../a.png") is None
    assert storage.key_from_url("https://other/1/a.png") is None
