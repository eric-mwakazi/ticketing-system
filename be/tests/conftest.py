"""
Shared fixtures. Environment is set before the app is imported so tests use
an isolated SQLite database and never touch real AWS.
"""

import os
import tempfile
from dataclasses import dataclass

_tmp_dir = tempfile.mkdtemp(prefix="ticketing-tests-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_dir}/test.db"
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 32
os.environ["AWS_ACCESS_KEY_ID"] = "testing"
os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
os.environ["AWS_DEFAULT_REGION"] = "eu-west-1"
os.environ.pop("AWS_REGION", None)
os.environ.pop("AWS_PROFILE", None)
# A local .env may define a default admin; tests must start with none.
# The existing tests cover the AWS S3 path, whatever a local .env says.
os.environ["USE_AWS_S3_AND_SSMs"] = "true"  # noqa: SIM112 (the name as specified)
os.environ.pop("USE_AWS_S3_AND_SSMS", None)
os.environ.pop("AWS_LOCAL_S3", None)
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
from tests.helpers import assign_ticket, create_ticket  # noqa: E402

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


@dataclass
class Desk:
    """A ready-made cast for ticket tests.

    creator: a customer who files tickets. assignee: a support user in the
    backend team. other: a customer with no part in the ticket. admin: an
    admin. `ticket()` files a pending ticket as the creator; `assigned()`
    files one and has the admin assign it to the assignee (status todo).
    """

    client: TestClient
    creator: dict[str, str]
    creator_id: int
    assignee: dict[str, str]
    assignee_id: int
    other: dict[str, str]
    other_id: int
    admin: dict[str, str]
    admin_id: int
    team_id: int

    def ticket(self, **extra: Any) -> int:
        res = create_ticket(self.client, self.creator, **extra)
        assert res.status_code == 201, res.text
        return int(res.json()["data"]["id"])

    def assigned(self, **extra: Any) -> int:
        ticket_id = self.ticket(**extra)
        res = assign_ticket(
            self.client, self.admin, ticket_id, self.team_id, self.assignee_id
        )
        assert res.status_code == 200, res.text
        return ticket_id


@pytest.fixture
def desk(client: TestClient) -> Desk:
    creator = register(client, "creator@example.com")
    assignee = register(client, "assignee@example.com", UserRole.SUPPORT)
    other = register(client, "other@example.com")
    admin = register(client, "admin@example.com", UserRole.ADMIN)
    teams = client.get("/api/teams", headers=admin).json()["data"]
    backend = next(t["id"] for t in teams if t["name"] == "backend")
    assignee_id = user_id_of("assignee@example.com")
    joined = client.post(
        f"/api/users/{assignee_id}/teams",
        json={"team_ids": [backend]},
        headers=admin,
    )
    assert joined.status_code == 200
    return Desk(
        client=client,
        creator=creator,
        creator_id=user_id_of("creator@example.com"),
        assignee=assignee,
        assignee_id=assignee_id,
        other=other,
        other_id=user_id_of("other@example.com"),
        admin=admin,
        admin_id=user_id_of("admin@example.com"),
        team_id=int(backend),
    )
