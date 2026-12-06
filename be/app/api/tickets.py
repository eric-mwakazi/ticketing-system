"""
Ticket endpoints.

Life of a ticket:

    pending --(admin assigns a team and a user)--> todo
    todo --> in_progress --> in_review --> in_progress (changes needed)
    any open status --(only the creator)--> closed

Rules:
- Anyone logged in can create a ticket. It starts as `pending`.
- The creator may hand it to another active user straight away (an admin
  if they are unsure). It then starts as `todo` with that person as the
  assignee and no team; an admin can still set a team later.
- Only an admin assigns it (to an active team and one of that team's
  members). Assigning a pending ticket moves it to `todo`.
- The assignee (or an admin) moves it forward: todo, in_progress, in_review.
  The creator, assignee or an admin can send it back from in_review.
- Only the person who created the ticket can close it. Not even an admin.
  A closed ticket cannot be changed any more.
- A ticket is visible only to its creator, its assignee and admins.
"""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

import app.api.utils as utils
from app import notifications, storage
from app.api.deps import AdminUser, CurrentUser, DbSession
from app.models import (
    Team,
    TeamStatus,
    Ticket,
    TicketAttachment,
    TicketStatus,
    TicketStatusHistory,
    User,
    UserRole,
)
from app.schemas import (
    AssignTicketRequest,
    TicketCreate,
    TicketStatusRequest,
    TicketUpdate,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tickets", tags=["tickets"])

# Moves the assignee (or an admin) may make. Closing is handled separately.
FORWARD_MOVES = {
    (TicketStatus.TODO, TicketStatus.IN_PROGRESS),
    (TicketStatus.IN_PROGRESS, TicketStatus.IN_REVIEW),
}
# Sending work back after review: the creator can ask for changes too.
BACK_MOVES = {(TicketStatus.IN_REVIEW, TicketStatus.IN_PROGRESS)}


def is_admin(user: User) -> bool:
    return user.role == UserRole.ADMIN.value


def can_view(user: User, ticket: Ticket) -> bool:
    return (
        is_admin(user)
        or ticket.created_by_id == user.id
        or ticket.assigned_to_id == user.id
    )


def get_visible_ticket(db: DbSession, user: User, ticket_id: int) -> Ticket:
    """The ticket, or 404. People who may not see it get the same 404."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or not can_view(user, ticket):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
    return ticket


def _person(user: User | None) -> dict[str, Any] | None:
    return None if user is None else {"id": user.id, "name": user.name}


def ticket_out(ticket: Ticket, detail: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": ticket.id,
        "title": ticket.title,
        "description": ticket.description,
        "status": ticket.status.value,
        "created_by": _person(ticket.creator),
        "assigned_to": _person(ticket.assignee),
        "team": (
            None
            if ticket.team is None
            else {
                "id": ticket.team.id,
                "name": ticket.team.name,
                "status": ticket.team.status.value,
            }
        ),
        "attachments": [a.url for a in ticket.attachments],
        "created_at": ticket.created_at.isoformat(),
        "updated_at": ticket.updated_at.isoformat(),
        "closed_at": ticket.closed_at.isoformat() if ticket.closed_at else None,
    }
    if detail:
        out["history"] = [
            {
                "from_status": h.from_status.value if h.from_status else None,
                "to_status": h.to_status.value,
                "changed_by_id": h.changed_by_id,
                "changed_at": h.changed_at.isoformat(),
            }
            for h in ticket.history
        ]
    return out


def _attachment_urls(
    user: User,
    owner_id: int,
    urls: list[str],
    already_attached: frozenset[str] = frozenset(),
) -> list[str]:
    """Check every new URL is a file `owner_id` uploaded; return clean URLs.

    `owner_id` is the ticket's creator. URLs already on the ticket are
    kept as they are and not checked again.
    """
    if not urls:
        return []
    cleaned = []
    try:
        for url in urls:
            if url.split("?", 1)[0] in already_attached:
                cleaned.append(url.split("?", 1)[0])
                continue
            key = storage.key_from_url(url)
            if key is None:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    f"Not a file uploaded through this API: {url}",
                )
            if key.split("/", 1)[0] != str(owner_id):
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "You can only attach files you uploaded yourself"
                    if owner_id == user.id
                    else "Attachments must be files the ticket's "
                    "creator uploaded",
                )
            cleaned.append(storage.object_url(key))
    except storage.StorageNotConfiguredError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"File storage is not configured. {exc}",
        ) from exc
    except storage.STORAGE_ERRORS as exc:
        logger.exception("Could not check attachment URLs")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "File storage error"
        ) from exc
    return list(dict.fromkeys(cleaned))


def _record(
    db: DbSession,
    ticket: Ticket,
    old: TicketStatus | None,
    new: TicketStatus,
    user: User,
) -> None:
    db.add(
        TicketStatusHistory(
            ticket_id=ticket.id,
            from_status=old,
            to_status=new,
            changed_by_id=user.id,
        )
    )


def _creation_assignee(db: DbSession, creator: User, user_id: int) -> User:
    """The person a new ticket is handed to, or the matching error."""
    if user_id == creator.id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "You cannot assign a ticket to yourself",
        )
    assignee = db.get(User, user_id)
    if assignee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if not assignee.is_active:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "That user's account is disabled"
        )
    return assignee


@router.post("", status_code=status.HTTP_201_CREATED)
def create_ticket(
    body: TicketCreate, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    urls = _attachment_urls(user, user.id, body.attachments)
    assignee = (
        None
        if body.assigned_to_id is None
        else _creation_assignee(db, user, body.assigned_to_id)
    )
    ticket = Ticket(
        title=body.title,
        description=body.description,
        created_by_id=user.id,
        status=TicketStatus.PENDING,
        attachments=[TicketAttachment(url=u) for u in urls],
    )
    db.add(ticket)
    db.flush()  # get the id for the history row
    _record(db, ticket, None, TicketStatus.PENDING, user)
    if assignee is not None:
        ticket.assigned_to_id = assignee.id
        ticket.status = TicketStatus.TODO
        _record(db, ticket, TicketStatus.PENDING, TicketStatus.TODO, user)
    notifications.new_ticket(db, ticket, user, assignee)
    db.commit()
    logger.info("Ticket created: id=%s by=%s", ticket.id, user.id)
    return utils.resp(
        status.HTTP_201_CREATED,
        "success",
        "ticket created",
        ticket_out(ticket, detail=True),
    )


@router.get("")
def list_tickets(
    user: CurrentUser,
    db: DbSession,
    ticket_status: Annotated[
        TicketStatus | None, Query(alias="status", description="Filter")
    ] = None,
    team_id: Annotated[int | None, Query(description="Filter")] = None,
    assigned_to_id: Annotated[int | None, Query(description="Filter")] = None,
    created_by_id: Annotated[int | None, Query(description="Filter")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """Newest first. Admins see every ticket; everyone else sees their own."""
    query = select(Ticket)
    if not is_admin(user):
        query = query.where(
            or_(
                Ticket.created_by_id == user.id,
                Ticket.assigned_to_id == user.id,
            )
        )
    if ticket_status is not None:
        query = query.where(Ticket.status == ticket_status)
    if team_id is not None:
        query = query.where(Ticket.team_id == team_id)
    if assigned_to_id is not None:
        query = query.where(Ticket.assigned_to_id == assigned_to_id)
    if created_by_id is not None:
        query = query.where(Ticket.created_by_id == created_by_id)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    page = (
        query.options(
            selectinload(Ticket.attachments),
            selectinload(Ticket.creator),
            selectinload(Ticket.assignee),
            selectinload(Ticket.team),
        )
        .order_by(Ticket.id.desc())
        .limit(limit)
        .offset(offset)
    )
    tickets = [ticket_out(t) for t in db.scalars(page)]
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "tickets",
        {"total": total, "limit": limit, "offset": offset, "tickets": tickets},
    )


@router.get("/{ticket_id}")
def get_ticket(
    ticket_id: int, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    ticket = get_visible_ticket(db, user, ticket_id)
    return utils.resp(
        status.HTTP_200_OK, "success", "ticket", ticket_out(ticket, detail=True)
    )


@router.patch("/{ticket_id}")
def update_ticket(
    ticket_id: int, body: TicketUpdate, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    """Edit title, description, attachments and/or the assignment.

    The creator or an admin can edit the content; only an admin can
    change the team and assignee. Everything is checked before
    anything is saved, so a rejected request changes nothing.
    """
    ticket = get_visible_ticket(db, user, ticket_id)
    sent = body.model_fields_set
    changes_assignment = "team_id" in sent
    changes_content = bool(sent & {"title", "description", "attachments"})

    if ticket.status == TicketStatus.CLOSED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ticket is closed")
    if changes_assignment and not is_admin(user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only an admin can assign a ticket"
        )
    if changes_content and not (
        is_admin(user) or ticket.created_by_id == user.id
    ):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Only the creator or an admin can edit a ticket",
        )

    # Check everything first ...
    urls = None
    if "attachments" in sent and body.attachments is not None:
        urls = _attachment_urls(
            user,
            ticket.created_by_id,
            body.attachments,
            frozenset(a.url for a in ticket.attachments),
        )
    assignment = None
    if changes_assignment and body.team_id is not None:
        assignment = _resolve_assignment(
            db, body.team_id, body.assigned_to_id or 0
        )

    # ... then save.
    if body.title is not None:
        ticket.title = body.title
    if body.description is not None:
        ticket.description = body.description
    if urls is not None:
        current = {a.url: a for a in ticket.attachments}
        ticket.attachments = [
            current.get(u) or TicketAttachment(url=u) for u in urls
        ]
    if assignment is not None:
        _apply_assignment(db, ticket, *assignment, user)
    db.commit()
    logger.info(
        "Ticket updated: id=%s fields=%s by=%s",
        ticket.id,
        sorted(sent),
        user.id,
    )
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "ticket updated",
        ticket_out(ticket, detail=True),
    )


def _resolve_assignment(
    db: DbSession, team_id: int, assigned_to_id: int
) -> tuple[Team, User]:
    """The active team and a member of it, or the matching 404/409."""
    team = db.get(Team, team_id)
    if team is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Team not found")
    if team.status != TeamStatus.ACTIVE:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Tickets can only go to an active team"
        )
    assignee = db.get(User, assigned_to_id)
    if assignee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if not assignee.is_active:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "That user's account is disabled"
        )
    if team.id not in assignee.teams:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "That user is not a member of this team"
        )
    return team, assignee


def _apply_assignment(
    db: DbSession, ticket: Ticket, team: Team, assignee: User, admin: User
) -> None:
    """Set team and assignee. A pending ticket becomes todo."""
    changed = ticket.team_id != team.id or ticket.assigned_to_id != assignee.id
    ticket.team_id = team.id
    ticket.assigned_to_id = assignee.id
    if ticket.status == TicketStatus.PENDING:
        ticket.status = TicketStatus.TODO
        _record(db, ticket, TicketStatus.PENDING, TicketStatus.TODO, admin)
        changed = True
    if changed:
        notifications.assigned(db, ticket, team, assignee, admin)


@router.patch("/{ticket_id}/assignment")
def assign_ticket(
    ticket_id: int, body: AssignTicketRequest, admin: AdminUser, db: DbSession
) -> dict[str, Any]:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ticket not found")
    if ticket.status == TicketStatus.CLOSED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ticket is closed")

    team, assignee = _resolve_assignment(db, body.team_id, body.assigned_to_id)
    _apply_assignment(db, ticket, team, assignee, admin)
    db.commit()
    logger.info(
        "Ticket assigned: id=%s team=%s user=%s by=%s",
        ticket.id,
        team.id,
        assignee.id,
        admin.id,
    )
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "ticket assigned",
        ticket_out(ticket, detail=True),
    )


@router.patch("/{ticket_id}/status")
def change_status(
    ticket_id: int,
    body: TicketStatusRequest,
    user: CurrentUser,
    db: DbSession,
) -> dict[str, Any]:
    ticket = get_visible_ticket(db, user, ticket_id)
    old, new = ticket.status, body.status
    is_creator = ticket.created_by_id == user.id
    is_assignee = ticket.assigned_to_id == user.id

    if old == TicketStatus.CLOSED:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ticket is closed")
    if new == old:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Ticket is already {old.value}"
        )

    if new == TicketStatus.CLOSED:
        if not is_creator:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Only the person who created the ticket can close it",
            )
    else:
        if old == TicketStatus.PENDING:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Assign the ticket to a team and user first",
            )
        if (old, new) in BACK_MOVES:
            allowed = is_creator or is_assignee or is_admin(user)
        elif (old, new) in FORWARD_MOVES:
            allowed = is_assignee or is_admin(user)
        else:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"A ticket cannot move from {old.value} to {new.value}",
            )
        if not allowed:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Only the assignee or an admin can change this ticket's status",
            )

    ticket.status = new
    if new == TicketStatus.CLOSED:
        ticket.closed_at = func.now()
    _record(db, ticket, old, new, user)
    notifications.status_changed(db, ticket, new, user)
    db.commit()
    logger.info(
        "Ticket status: id=%s %s -> %s by=%s",
        ticket.id,
        old.value,
        new.value,
        user.id,
    )
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "status updated",
        ticket_out(ticket, detail=True),
    )
