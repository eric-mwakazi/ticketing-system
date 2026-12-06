"""
Admin actions on users: add and list users, change a role and manage team
membership.
A user can be in at most MAX_TEAMS_PER_USER teams, and only active teams can
be assigned. A user can view their own teams.
"""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

import app.api.utils as utils
from app.api.deps import AdminUser, CurrentUser, DbSession
from app.api.teams import team_out
from app.models import Role, RoleStatus, Team, TeamStatus, User, UserRole
from app.schemas import (
    MAX_TEAMS_PER_USER,
    AdminCreateUserRequest,
    AdminResetPasswordRequest,
    AssignTeamsRequest,
    EmailLookupRequest,
    UpdateRoleRequest,
    UserStatusRequest,
)
from app.security import hash_password

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/users", tags=["users"])


def _get_user(db: DbSession, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


def _existing_role(
    db: DbSession, name: str, *, must_be_active: bool = False
) -> str:
    """Return the lowercased role name.

    Raises 422 if there is no such role, and 409 if the role must be
    active (it is being assigned) but is not.
    """
    name = name.strip().lower()
    role = db.scalar(select(Role).where(Role.name == name))
    if role is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Unknown role: {name!r}. See GET /api/roles",
        )
    if must_be_active and role.status != RoleStatus.ACTIVE:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Only active roles can be assigned. Inactive: {name!r}",
        )
    return name


def _user_out(user: User, teams: dict[int, Team]) -> dict[str, Any]:
    """A user as returned to admins. Never includes the password hash."""
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "is_available": user.is_available,
        "status": "active" if user.is_active else "disabled",
        "teams": [team_out(teams[i]) for i in user.teams if i in teams],
        "created_at": (
            user.created_at.isoformat() if user.created_at else None
        ),
    }


def _user_teams(db: DbSession, user: User) -> dict[str, Any]:
    teams = {
        t.id: t for t in db.scalars(select(Team).where(Team.id.in_(user.teams)))
    }
    return {
        "user_id": user.id,
        "teams": [team_out(teams[i]) for i in user.teams if i in teams],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(
    body: AdminCreateUserRequest, admin: AdminUser, db: DbSession
) -> dict[str, Any]:
    """Add a person with a role (and teams) in one step. Admin only.

    Everything is checked before anything is saved. The password is set here
    and hashed like any other; the person can log in with it straight away.
    """
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already in use")
    role = _existing_role(db, body.role, must_be_active=True)

    found = {
        t.id: t
        for t in db.scalars(select(Team).where(Team.id.in_(body.team_ids)))
    }
    missing = [i for i in body.team_ids if i not in found]
    if missing:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"Team not found: {missing}"
        )
    inactive = [t.name for t in found.values() if t.status != TeamStatus.ACTIVE]
    if inactive:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Only active teams can be assigned. Inactive: {inactive}",
        )

    user = User(
        name=body.name,
        email=email,
        password_hash=hash_password(body.password),
        role=role,
        teams=list(body.team_ids),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # someone else used the email a moment ago
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Email already in use"
        ) from None
    logger.info(
        "User added by admin: id=%s role=%s by=%s", user.id, role, admin.id
    )
    teams = {t.id: t for t in db.scalars(select(Team))}
    return utils.resp(
        status.HTTP_201_CREATED,
        "success",
        "user created",
        _user_out(user, teams),
    )


@router.get("")
def list_users(
    _: AdminUser,
    db: DbSession,
    role: Annotated[
        str | None, Query(description="Filter by role name")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """List users, oldest first, so an admin can find the id to act on."""
    query = select(User)
    if role is not None:
        query = query.where(User.role == _existing_role(db, role))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    users = db.scalars(
        query.order_by(User.id).limit(limit).offset(offset)
    ).all()

    teams = {t.id: t for t in db.scalars(select(Team))}
    items = [_user_out(u, teams) for u in users]
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "users",
        {"total": total, "limit": limit, "offset": offset, "users": items},
    )


@router.get("/assignable")
def list_assignable(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> dict[str, Any]:
    """Who anyone can hand a new ticket to: active users except yourself.

    Only id, name and role are shown (no email), admins first.
    """
    rows = db.scalars(
        select(User)
        .where(User.is_active.is_(True), User.id != user.id)
        .order_by(User.role != UserRole.ADMIN.value, User.name, User.id)
        .limit(limit)
    )
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "assignable users",
        {"users": [{"id": u.id, "name": u.name, "role": u.role} for u in rows]},
    )


@router.post("/getuserbyemail")
def get_user_by_email(
    body: EmailLookupRequest, _: AdminUser, db: DbSession
) -> dict[str, Any]:
    """Find one user by email (case-insensitive). Admin only."""
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    teams = {t.id: t for t in db.scalars(select(Team))}
    return utils.resp(
        status.HTTP_200_OK, "success", "user", _user_out(user, teams)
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
    role = _existing_role(db, body.role, must_be_active=True)
    user.role = role
    db.commit()
    logger.info(
        "Role changed: user=%s role=%s by=%s",
        user.id,
        role,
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
            "role": user.role,
        },
    )


@router.patch("/{user_id}/password")
def reset_password(
    user_id: int,
    body: AdminResetPasswordRequest,
    admin: AdminUser,
    db: DbSession,
) -> dict[str, Any]:
    """Set a new password for someone. Their current sessions end."""
    user = _get_user(db, user_id)
    user.password_hash = hash_password(body.password)
    user.token_version += 1
    db.commit()
    logger.info("Password reset: user=%s by=%s", user.id, admin.id)
    return utils.resp(
        status.HTTP_200_OK, "success", "password reset", {"id": user.id}
    )


@router.patch("/{user_id}/status")
def set_user_status(
    user_id: int, body: UserStatusRequest, admin: AdminUser, db: DbSession
) -> dict[str, Any]:
    """Disable an account (no login, sessions end) or enable it again."""
    if admin.id == user_id:
        # Same reason as for roles: another admin has to do it.
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You cannot disable your own account"
        )
    user = _get_user(db, user_id)
    active = body.status == "active"
    if user.is_active and not active:
        user.token_version += 1
    user.is_active = active
    db.commit()
    logger.info(
        "User status: user=%s status=%s by=%s", user.id, body.status, admin.id
    )
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "user enabled" if active else "user disabled",
        {"id": user.id, "status": body.status},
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
