"""
Team endpoints. Anyone logged in can list teams; only admins can add, update
or remove them. "Removing" a team sets it to inactive: it stays in the table
(so existing memberships still make sense) but cannot be assigned to users.
"""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

import app.api.utils as utils
from app.api.deps import AdminUser, CurrentUser, DbSession
from app.models import Team, TeamStatus
from app.schemas import TeamCreate, TeamUpdate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/teams", tags=["teams"])


def team_out(team: Team) -> dict[str, Any]:
    return {
        "id": team.id,
        "name": team.name,
        "description": team.description,
        "status": team.status.value,
    }


def _get_team(db: DbSession, team_id: int) -> Team:
    team = db.get(Team, team_id)
    if team is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Team not found")
    return team


def _name_taken(
    db: DbSession, name: str, exclude_id: int | None = None
) -> bool:
    query = select(Team.id).where(Team.name == name)
    if exclude_id is not None:
        query = query.where(Team.id != exclude_id)
    return db.scalar(query) is not None


def _commit(db: DbSession) -> None:
    try:
        db.commit()
    except IntegrityError:  # concurrent request used the same name
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Team name already in use"
        ) from None


@router.get("")
def list_teams(
    _: CurrentUser,
    db: DbSession,
    team_status: Annotated[
        TeamStatus | None,
        Query(alias="status", description="Filter by status"),
    ] = None,
) -> dict[str, Any]:
    query = select(Team).order_by(Team.id)
    if team_status is not None:
        query = query.where(Team.status == team_status)
    teams = [team_out(t) for t in db.scalars(query)]
    return utils.resp(status.HTTP_200_OK, "success", "teams", teams)


@router.post("", status_code=status.HTTP_201_CREATED)
def add_team(body: TeamCreate, _: AdminUser, db: DbSession) -> dict[str, Any]:
    if _name_taken(db, body.name):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Team name already in use"
        )
    team = Team(name=body.name, description=body.description)
    db.add(team)
    _commit(db)
    logger.info("Team added: id=%s name=%s", team.id, team.name)
    return utils.resp(
        status.HTTP_201_CREATED, "success", "team created", team_out(team)
    )


@router.patch("/{team_id}")
def update_team(
    team_id: int, body: TeamUpdate, _: AdminUser, db: DbSession
) -> dict[str, Any]:
    team = _get_team(db, team_id)
    fields = body.model_fields_set
    if body.name is not None and _name_taken(db, body.name, exclude_id=team.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Team name already in use"
        )
    if body.name is not None:
        team.name = body.name
    if "description" in fields:
        team.description = body.description
    if body.status is not None:
        team.status = body.status
    _commit(db)
    logger.info("Team updated: id=%s fields=%s", team.id, sorted(fields))
    return utils.resp(
        status.HTTP_200_OK, "success", "team updated", team_out(team)
    )


@router.delete("/{team_id}")
def remove_team(team_id: int, _: AdminUser, db: DbSession) -> dict[str, Any]:
    team = _get_team(db, team_id)
    team.status = TeamStatus.INACTIVE
    _commit(db)
    logger.info("Team removed (inactive): id=%s", team.id)
    return utils.resp(
        status.HTTP_200_OK, "success", "team removed", team_out(team)
    )
