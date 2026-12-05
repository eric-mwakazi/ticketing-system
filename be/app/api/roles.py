"""
Role endpoints (admin only): list, add, update and delete roles.

A user's role is the role's name, stored on the user. The built-in roles
(customer, support, admin) cannot be renamed because the code gives them
special permissions; their description can be changed. Roles an admin adds
are labels with customer-level access, and can be renamed freely (users who
have the role follow the new name).
"""

import logging
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

import app.api.utils as utils
from app.api.deps import AdminUser, DbSession
from app.models import Role, RoleStatus, User
from app.schemas import RoleCreate, RoleUpdate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/roles", tags=["roles"])


def role_out(role: Role) -> dict[str, Any]:
    return {
        "id": role.id,
        "name": role.name,
        "description": role.description,
        "is_system": role.is_system,
        "status": role.status.value,
    }


def _name_taken(
    db: DbSession, name: str, exclude_id: int | None = None
) -> bool:
    query = select(Role.id).where(Role.name == name)
    if exclude_id is not None:
        query = query.where(Role.id != exclude_id)
    return db.scalar(query) is not None


def _commit(db: DbSession) -> None:
    try:
        db.commit()
    except IntegrityError:  # concurrent request used the same name
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Role name already in use"
        ) from None


@router.get("")
def list_roles(
    _: AdminUser,
    db: DbSession,
    role_status: Annotated[
        Literal["active", "inactive", "all"],
        Query(
            alias="status",
            description="Which roles to list. Defaults to active only.",
        ),
    ] = "active",
) -> dict[str, Any]:
    query = select(Role).order_by(Role.id)
    if role_status != "all":
        query = query.where(Role.status == RoleStatus(role_status))
    roles = [role_out(r) for r in db.scalars(query)]
    return utils.resp(status.HTTP_200_OK, "success", "roles", roles)


@router.post("", status_code=status.HTTP_201_CREATED)
def add_role(body: RoleCreate, _: AdminUser, db: DbSession) -> dict[str, Any]:
    if _name_taken(db, body.name):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Role name already in use"
        )
    role = Role(name=body.name, description=body.description, is_system=False)
    db.add(role)
    _commit(db)
    logger.info("Role added: id=%s name=%s", role.id, role.name)
    return utils.resp(
        status.HTTP_201_CREATED, "success", "role created", role_out(role)
    )


@router.patch("/{role_id}")
def update_role(
    role_id: int, body: RoleUpdate, _: AdminUser, db: DbSession
) -> dict[str, Any]:
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")

    old_name = role.name
    if body.name is not None and body.name != old_name:
        if role.is_system:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Built-in roles cannot be renamed"
            )
        if _name_taken(db, body.name, exclude_id=role.id):
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Role name already in use"
            )
        role.name = body.name
        # Users hold the role by name, so they follow the rename.
        db.execute(
            update(User).where(User.role == old_name).values(role=body.name)
        )
    if body.status is not None:
        if role.is_system and body.status != RoleStatus.ACTIVE:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Built-in roles cannot be deactivated",
            )
        role.status = body.status
    if "description" in body.model_fields_set:
        role.description = body.description
    _commit(db)
    logger.info(
        "Role updated: id=%s fields=%s", role.id, sorted(body.model_fields_set)
    )
    return utils.resp(
        status.HTTP_200_OK, "success", "role updated", role_out(role)
    )


@router.delete("/{role_id}")
def delete_role(role_id: int, _: AdminUser, db: DbSession) -> dict[str, Any]:
    """Delete a role nobody has. Built-in roles cannot be deleted, and a role
    people still hold must be emptied first (or deactivated instead)."""
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    if role.is_system:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Built-in roles cannot be deleted"
        )
    holders = db.scalar(
        select(func.count()).select_from(User).where(User.role == role.name)
    )
    if holders:
        people = "person has" if holders == 1 else "people have"
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"{holders} {people} this role. Give them another role first.",
        )
    db.delete(role)
    db.commit()
    logger.info("Role deleted: id=%s name=%s", role_id, role.name)
    return utils.resp(
        status.HTTP_200_OK, "success", "role deleted", {"id": role_id}
    )
