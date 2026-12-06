import re
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.models.enums import RoleStatus, TeamStatus, TicketStatus
from app.models.role import ROLE_NAME_MAX_LENGTH

MAX_TEAMS_PER_USER = 4


def _check_bcrypt_limit(value: str) -> str:
    if len(value.encode()) > 72:
        raise ValueError("password must be at most 72 bytes")
    return value


class SignupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    _pw = field_validator("password")(_check_bcrypt_limit)


class AdminResetPasswordRequest(BaseModel):
    password: str = Field(min_length=8, max_length=72)

    _pw = field_validator("password")(_check_bcrypt_limit)


class UserStatusRequest(BaseModel):
    status: Literal["active", "disabled"]


class AdminCreateUserRequest(SignupRequest):
    """An admin adds a person: same details as signup, plus a role and teams."""

    role: str = Field(
        default="customer", min_length=1, max_length=ROLE_NAME_MAX_LENGTH
    )
    team_ids: list[int] = Field(default_factory=list, max_length=4)

    @field_validator("team_ids")
    @classmethod
    def _unique_teams(cls, value: list[int]) -> list[int]:
        return list(dict.fromkeys(value))  # drop duplicates, keep order


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


def _clean_team_name(value: str) -> str:
    name = value.strip().lower()
    if len(name) < 2:
        raise ValueError("name must be at least 2 characters")
    return name


class TeamCreate(BaseModel):
    name: str = Field(max_length=50)
    description: str | None = Field(default=None, max_length=255)

    _name = field_validator("name")(_clean_team_name)


class TeamUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    name: str | None = Field(default=None, max_length=50)
    description: str | None = Field(default=None, max_length=255)
    status: TeamStatus | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return None if value is None else _clean_team_name(value)

    @model_validator(mode="after")
    def _at_least_one_field(self) -> "TeamUpdate":
        if not self.model_fields_set:
            raise ValueError("send at least one of: name, description, status")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("status cannot be null")
        return self


class EmailLookupRequest(BaseModel):
    email: EmailStr


class UpdateRoleRequest(BaseModel):
    role: str = Field(min_length=1, max_length=ROLE_NAME_MAX_LENGTH)


_ROLE_NAME = re.compile(r"^[a-z][a-z0-9_-]*$")


def _clean_role_name(value: str) -> str:
    name = value.strip().lower()
    if len(name) < 2 or not _ROLE_NAME.match(name):
        raise ValueError(
            "name must start with a letter and use only letters, numbers, "
            "- and _ (at least 2 characters)"
        )
    return name


class RoleCreate(BaseModel):
    name: str = Field(max_length=ROLE_NAME_MAX_LENGTH)
    description: str | None = Field(default=None, max_length=255)

    _name = field_validator("name")(_clean_role_name)


class RoleUpdate(BaseModel):
    """Only the fields that are sent are changed."""

    name: str | None = Field(default=None, max_length=ROLE_NAME_MAX_LENGTH)
    description: str | None = Field(default=None, max_length=255)
    status: RoleStatus | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return None if value is None else _clean_role_name(value)

    @model_validator(mode="after")
    def _at_least_one_field(self) -> "RoleUpdate":
        if not self.model_fields_set:
            raise ValueError("send at least one of: name, description, status")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("status cannot be null")
        return self


class AssignTeamsRequest(BaseModel):
    team_ids: list[int] = Field(min_length=1, max_length=MAX_TEAMS_PER_USER)

    @field_validator("team_ids")
    @classmethod
    def _unique(cls, value: list[int]) -> list[int]:
        return list(dict.fromkeys(value))  # drop duplicates, keep order


MAX_ATTACHMENTS_PER_TICKET = 10


def _not_blank(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("must not be blank")
    return value


def _clean_urls(value: list[str]) -> list[str]:
    cleaned = [_not_blank(url) for url in value]
    if any(len(url) > 1024 for url in cleaned):
        raise ValueError("attachment URL is too long")
    return list(dict.fromkeys(cleaned))  # drop duplicates, keep order


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=10000)
    # Object URLs returned by POST /api/files/postfile.
    attachments: list[str] = Field(
        default_factory=list, max_length=MAX_ATTACHMENTS_PER_TICKET
    )
    # Hand the ticket straight to this person (an admin, if unsure). Leave
    # out to let an admin choose; the ticket then starts as pending.
    assigned_to_id: int | None = Field(default=None, ge=1)

    _text = field_validator("title", "description")(_not_blank)

    _urls = field_validator("attachments")(_clean_urls)


class TicketUpdate(BaseModel):
    """Only the fields that are sent are changed.

    `attachments` replaces the whole list. `team_id` and `assigned_to_id`
    must be sent together.
    """

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(
        default=None, min_length=1, max_length=10000
    )
    attachments: list[str] | None = Field(
        default=None, max_length=MAX_ATTACHMENTS_PER_TICKET
    )
    team_id: int | None = None
    assigned_to_id: int | None = None

    @field_validator("title", "description")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return None if value is None else _not_blank(value)

    @field_validator("attachments")
    @classmethod
    def _urls(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _clean_urls(value)

    @model_validator(mode="after")
    def _check_fields(self) -> "TicketUpdate":
        sent = self.model_fields_set
        if not sent:
            raise ValueError(
                "send at least one of: title, description, attachments, "
                "team_id and assigned_to_id"
            )
        for name in sent:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        if ("team_id" in sent) != ("assigned_to_id" in sent):
            raise ValueError("team_id and assigned_to_id must be sent together")
        return self


class AssignTicketRequest(BaseModel):
    team_id: int
    assigned_to_id: int


class TicketStatusRequest(BaseModel):
    status: TicketStatus

    @field_validator("status", mode="before")
    @classmethod
    def _friendly(cls, value: object) -> object:
        # Accept "In Progress" and "in-progress" as well as "in_progress".
        if isinstance(value, str):
            return value.strip().lower().replace(" ", "_").replace("-", "_")
        return value


class MarkReadRequest(BaseModel):
    """Mark some notifications read (`ids`), or all of them (`all`)."""

    ids: list[int] | None = Field(default=None, max_length=100)
    all: bool = False

    @model_validator(mode="after")
    def _one_choice(self) -> "MarkReadRequest":
        if bool(self.ids) == self.all:
            raise ValueError("send either a non-empty ids list or all: true")
        return self


class CommentRequest(BaseModel):
    body: str = Field(min_length=1, max_length=5000)

    _text = field_validator("body")(_not_blank)


class AlertmanagerAlert(BaseModel):
    """One alert in an Alertmanager webhook payload (extra fields ignored)."""

    status: Literal["firing", "resolved"]
    labels: dict[str, str] = Field(default_factory=dict)
    annotations: dict[str, str] = Field(default_factory=dict)
    startsAt: str | None = None  # noqa: N815 (Alertmanager's field names)
    endsAt: str | None = None  # noqa: N815
    fingerprint: str | None = None


class AlertmanagerPayload(BaseModel):
    alerts: list[AlertmanagerAlert] = Field(max_length=200)


class ApiKeyCreate(BaseModel):
    """Make an alert API key that lasts a day, week, month (30 days) or until
    a date you choose (`expires_at`, at most one year ahead)."""

    name: str = Field(min_length=1, max_length=80)
    expires_in: Literal["day", "week", "month", "custom"]
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def _custom_needs_date(self) -> "ApiKeyCreate":
        if self.expires_in == "custom" and self.expires_at is None:
            raise ValueError("expires_at is required when expires_in is custom")
        return self
