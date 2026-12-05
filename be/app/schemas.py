import re

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.models.enums import RoleStatus, TeamStatus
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
