"""
Admin actions on users: list users, change a role and manage team membership.
A user can be in at most MAX_TEAMS_PER_USER teams, and only active teams can
be assigned. A user can view their own teams.
"""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

import app.api.utils as utils
from app.api.deps import AdminUser, CurrentUser, DbSession
from app.api.teams import team_out
from app.models import Team, TeamStatus, User, UserRole
from app.schemas import (
    MAX_TEAMS_PER_USER,
    AssignTeamsRequest,
    UpdateRoleRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/users", tags=["users"])


def _get_user(db: DbSession, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


def _user_teams(db: DbSession, user: User) -> dict[str, Any]:
    teams = {
        t.id: t for t in db.scalars(select(Team).where(Team.id.in_(user.teams)))
    }
    return {
        "user_id": user.id,
        "teams": [team_out(teams[i]) for i in user.teams if i in teams],
    }


@router.get("")
def list_users(
    _: AdminUser,
    db: DbSession,
    role: Annotated[
        UserRole | None, Query(description="Filter by role")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """List users, oldest first, so an admin can find the id to act on."""
    query = select(User)
    if role is not None:
        query = query.where(User.role == role)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    users = db.scalars(
        query.order_by(User.id).limit(limit).offset(offset)
    ).all()

    teams = {t.id: t for t in db.scalars(select(Team))}
    items = [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role.value,
            "is_available": u.is_available,
            "teams": [team_out(teams[i]) for i in u.teams if i in teams],
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in users
    ]
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "users",
        {"total": total, "limit": limit, "offset": offset, "users": items},
    )


@router.patch("/{user_id}/role")
def update_role(
    user_id: int, body: UpdateRoleRequest, admin: AdminUser, db: DbSession
) -> dict[str, Any]:
    if admin.id == user_id:
        # Stops an admin from locking everyone out by demoting themselves:
        # another admin has to do it.
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You cannot change your own role"
        )
    user = _get_user(db, user_id)
    user.role = body.role
    db.commit()
    logger.info(
        "Role changed: user=%s role=%s by=%s",
        user.id,
        body.role.value,
        admin.id,
    )
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "role updated",
        {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role.value,
        },
    )


@router.get("/{user_id}/teams")
def get_user_teams(
    user_id: int, current: CurrentUser, db: DbSession
) -> dict[str, Any]:
    if current.id != user_id and current.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")
    user = _get_user(db, user_id)
    return utils.resp(
        status.HTTP_200_OK, "success", "user teams", _user_teams(db, user)
    )


@router.post("/{user_id}/teams")
def assign_teams(
    user_id: int, body: AssignTeamsRequest, _: AdminUser, db: DbSession
) -> dict[str, Any]:
    user = _get_user(db, user_id)

    found = {
        t.id: t
        for t in db.scalars(select(Team).where(Team.id.in_(body.team_ids)))
    }
    missing = [i for i in body.team_ids if i not in found]
    if missing:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"Team not found: {missing}"
        )

    current = list(user.teams)
    new_ids = [i for i in body.team_ids if i not in current]  # already in: skip
    inactive = [
        found[i].name for i in new_ids if found[i].status != TeamStatus.ACTIVE
    ]
    if inactive:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Only active teams can be assigned. Inactive: {inactive}",
        )
    if len(current) + len(new_ids) > MAX_TEAMS_PER_USER:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"A user can be in at most {MAX_TEAMS_PER_USER} teams",
        )

    user.teams = [*current, *new_ids]  # new list so the change is detected
    db.commit()
    logger.info("Teams assigned: user=%s added=%s", user.id, new_ids)
    return utils.resp(
        status.HTTP_200_OK, "success", "teams assigned", _user_teams(db, user)
    )


@router.delete("/{user_id}/teams/{team_id}")
def remove_team_from_user(
    user_id: int, team_id: int, _: AdminUser, db: DbSession
) -> dict[str, Any]:
    user = _get_user(db, user_id)
    if team_id not in user.teams:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "User is not in this team"
        )
    user.teams = [i for i in user.teams if i != team_id]
    db.commit()
    logger.info("Team removed from user: user=%s team=%s", user.id, team_id)
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "team removed from user",
        _user_teams(db, user),
    )
