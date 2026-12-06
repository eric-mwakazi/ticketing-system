"""
Who gets told what. These helpers add notification rows inside the caller's
database transaction, so a notification exists if and only if the thing it
reports was saved.

| Event                      | Notified                                       |
| -------------------------- | ---------------------------------------------- |
| New ticket                 | all admins (except the creator)                |
| New ticket, given straight | the assignee ("to you"); other admins as usual |
| to someone by its creator  |                                                |
| Assigned or reassigned     | the creator, and the assignee                  |
| Status changed             | the creator and the assignee                   |
| Ticket closed (by creator) | the assignee                                   |
| Comment added              | the creator and the assignee; admins as well   |
|                            | while the ticket has no assignee yet           |

The person who did the thing is never notified about it.
"""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Notification,
    NotificationType,
    Team,
    Ticket,
    TicketStatus,
    User,
    UserRole,
)

STATUS_LABELS = {
    TicketStatus.PENDING: "Pending",
    TicketStatus.TODO: "To do",
    TicketStatus.IN_PROGRESS: "In progress",
    TicketStatus.IN_REVIEW: "In review",
    TicketStatus.CLOSED: "Closed",
}


def _short(text: str, limit: int = 60) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1].rstrip() + "…"


def _admin_ids(db: Session) -> set[int]:
    rows = db.scalars(select(User.id).where(User.role == UserRole.ADMIN.value))
    return set(rows)


def _participants(ticket: Ticket) -> set[int]:
    ids = {ticket.created_by_id, ticket.assigned_to_id}
    return {i for i in ids if i is not None}


def _notify(
    db: Session,
    ticket: Ticket,
    kind: NotificationType,
    message: str,
    recipients: Iterable[int],
    actor_id: int | None,
) -> None:
    """One row per recipient, never for the person who did it."""
    for user_id in sorted(set(recipients) - {actor_id}):
        db.add(
            Notification(
                user_id=user_id,
                ticket_id=ticket.id,
                actor_id=actor_id,
                type=kind,
                message=message,
            )
        )


def new_ticket(
    db: Session,
    ticket: Ticket,
    creator: User,
    assignee: User | None = None,
) -> None:
    """Tell the admins. If the creator gave it to someone, tell them too."""
    title = _short(ticket.title)
    admins = _admin_ids(db)
    if assignee is not None:
        # The assignee gets the more specific message below, not this one.
        admins -= {assignee.id}
    _notify(
        db,
        ticket,
        NotificationType.NEW_TICKET,
        f'{creator.name} filed ticket #{ticket.id}: "{title}"',
        admins,
        creator.id,
    )
    if assignee is not None:
        _notify(
            db,
            ticket,
            NotificationType.ASSIGNED_TO_YOU,
            f"{creator.name} filed ticket #{ticket.id} and assigned it to "
            f'you: "{title}"',
            {assignee.id},
            creator.id,
        )


def assigned(
    db: Session, ticket: Ticket, team: Team, assignee: User, admin: User
) -> None:
    title = _short(ticket.title)
    # If the creator is also the assignee they get just the "to you" message.
    _notify(
        db,
        ticket,
        NotificationType.ASSIGNED,
        f'Your ticket #{ticket.id} "{title}" was assigned to '
        f"{assignee.name} ({team.name})",
        {ticket.created_by_id} - {assignee.id},
        admin.id,
    )
    _notify(
        db,
        ticket,
        NotificationType.ASSIGNED_TO_YOU,
        f'Ticket #{ticket.id} was assigned to you: "{title}"',
        {assignee.id},
        admin.id,
    )


def status_changed(
    db: Session,
    ticket: Ticket,
    new: TicketStatus,
    actor: User,
) -> None:
    if new == TicketStatus.CLOSED:
        _notify(
            db,
            ticket,
            NotificationType.CLOSED,
            f"{actor.name} closed ticket #{ticket.id}",
            _participants(ticket),
            actor.id,
        )
        return
    _notify(
        db,
        ticket,
        NotificationType.STATUS_CHANGED,
        f"{actor.name} moved ticket #{ticket.id} to {STATUS_LABELS[new]}",
        _participants(ticket),
        actor.id,
    )


def comment_added(db: Session, ticket: Ticket, author: User, body: str) -> None:
    recipients = _participants(ticket)
    if ticket.assigned_to_id is None:
        # Nobody is handling it yet, so the people who assign it should know.
        recipients |= _admin_ids(db)
    _notify(
        db,
        ticket,
        NotificationType.COMMENT,
        f'{author.name} commented on ticket #{ticket.id}: "{_short(body, 80)}"',
        recipients,
        author.id,
    )
