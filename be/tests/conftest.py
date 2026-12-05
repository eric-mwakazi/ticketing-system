"""
Shared fixtures. Environment is set before the app is imported so tests use
an isolated SQLite database and never touch real AWS.
"""

import os
import tempfile

_tmp_dir = tempfile.mkdtemp(prefix="ticketing-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_dir}/test.db"
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 32
os.environ["AWS_ACCESS_KEY_ID"] = "testing"
os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
os.environ["AWS_DEFAULT_REGION"] = "eu-west-1"
os.environ.pop("AWS_REGION", None)
os.environ.pop("AWS_PROFILE", None)
# A local .env may define a default admin; tests must start with none.
os.environ["ADMIN_EMAIL"] = ""
os.environ["ADMIN_PASSWORD"] = ""

from collections.abc import Iterator  # noqa: E402
from typing import Any  # noqa: E402

import bcrypt  # noqa: E402
import boto3  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from moto import mock_aws  # noqa: E402
from sqlalchemy import select, update  # noqa: E402

from app import storage  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User, UserRole  # noqa: E402

BUCKET = "test-bucket"
REGION = "eu-west-1"
PASSWORD = "password123"


@pytest.fixture(autouse=True, scope="session")
def _fast_bcrypt() -> Iterator[None]:
    """Minimum bcrypt cost so tests that sign up/log in users stay fast."""
    real = bcrypt.gensalt
    bcrypt.gensalt = lambda rounds=4, prefix=b"2b": real(rounds, prefix)
    yield
    bcrypt.gensalt = real


@pytest.fixture(autouse=True)
def _clean_storage_state(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """No S3/SSM settings leak between tests (or in from a local .env)."""
    for name in (
        *storage._SETTING_NAMES,
        "SSM_PARAMETER_PREFIX",
        "AWS_REGION",  # a local .env may set these; tests must not see them
        "AWS_PROFILE",
    ):
        monkeypatch.delenv(name, raising=False)
    storage._cached_config = None
    yield
    storage._cached_config = None


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def s3(monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """Fake AWS with a bucket, and the app configured to use it."""
    with mock_aws():
        boto = boto3.client("s3", region_name=REGION)
        boto.create_bucket(
            Bucket=BUCKET,
            CreateBucketConfiguration={"LocationConstraint": REGION},
        )
        monkeypatch.setenv("S3_BUCKET", BUCKET)
        monkeypatch.setenv("S3_REGION", REGION)
        yield boto


def register(
    client: TestClient, email: str, role: UserRole | None = None
) -> dict[str, str]:
    """Create a user, optionally set its role, and return auth headers."""
    client.post(
        "/api/auth/signup",
        json={"name": "Test", "email": email, "password": PASSWORD},
    )
    if role is not None:
        with SessionLocal() as db:
            db.execute(
                update(User).where(User.email == email).values(role=role)
            )
            db.commit()
    res = client.post(
        "/api/auth/login", json={"email": email, "password": PASSWORD}
    )
    return {"skey": res.json()["data"]["idToken"]}


@pytest.fixture
def user_headers(client: TestClient) -> dict[str, str]:
    return register(client, "user@example.com")


@pytest.fixture
def other_headers(client: TestClient) -> dict[str, str]:
    return register(client, "other@example.com")


@pytest.fixture
def support_headers(client: TestClient) -> dict[str, str]:
    return register(client, "support@example.com", UserRole.SUPPORT)


@pytest.fixture
def admin_headers(client: TestClient) -> dict[str, str]:
    return register(client, "admin@example.com", UserRole.ADMIN)


def user_id_of(email: str) -> int:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        return user.id
