"""
Comments: the conversation on a ticket.

- The creator, the assignee and admins can read and add comments.
- Only the author can edit a comment. The author or an admin can delete it.
- A closed ticket is read-only: nothing can be added, edited or deleted.
- People who cannot see the ticket get 404, as on the ticket itself.
"""

import logging
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

import app.api.utils as utils
from app import notifications
from app.api.deps import CurrentUser, DbSession
from app.api.tickets import get_visible_ticket, is_admin
from app.models import Ticket, TicketComment, TicketStatus
from app.schemas import CommentRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tickets/{ticket_id}/comments", tags=["comments"])


def comment_out(comment: TicketComment) -> dict[str, Any]:
    return {
        "id": comment.id,
        "ticket_id": comment.ticket_id,
        "author": {"id": comment.author.id, "name": comment.author.name},
        "body": comment.body,
        "created_at": comment.created_at.isoformat(),
        "updated_at": comment.updated_at.isoformat(),
    }


def _writable(ticket: Ticket) -> None:
    if ticket.status == TicketStatus.CLOSED:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ticket is closed, comments are read-only"
        )


def _get_comment(
    db: DbSession, ticket: Ticket, comment_id: int
) -> TicketComment:
    comment = db.get(TicketComment, comment_id)
    if comment is None or comment.ticket_id != ticket.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comment not found")
    return comment


@router.post("", status_code=status.HTTP_201_CREATED)
def add_comment(
    ticket_id: int, body: CommentRequest, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    ticket = get_visible_ticket(db, user, ticket_id)
    _writable(ticket)
    comment = TicketComment(
        ticket_id=ticket.id, author_id=user.id, body=body.body
    )
    db.add(comment)
    db.flush()
    notifications.comment_added(db, ticket, user, body.body)
    db.commit()
    logger.info("Comment added: id=%s ticket=%s", comment.id, ticket.id)
    return utils.resp(
        status.HTTP_201_CREATED,
        "success",
        "comment added",
        comment_out(comment),
    )


@router.get("")
def list_comments(
    ticket_id: int,
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """The whole conversation, oldest first."""
    ticket = get_visible_ticket(db, user, ticket_id)
    query = select(TicketComment).where(TicketComment.ticket_id == ticket.id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    page = (
        query.options(selectinload(TicketComment.author))
        .order_by(TicketComment.id)
        .limit(limit)
        .offset(offset)
    )
    comments = [comment_out(c) for c in db.scalars(page)]
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "comments",
        {
            "total": total,
            "limit": limit,
            "offset": offset,
            "comments": comments,
        },
    )


@router.get("/{comment_id}")
def get_comment(
    ticket_id: int, comment_id: int, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    ticket = get_visible_ticket(db, user, ticket_id)
    comment = _get_comment(db, ticket, comment_id)
    return utils.resp(
        status.HTTP_200_OK, "success", "comment", comment_out(comment)
    )


@router.patch("/{comment_id}")
def update_comment(
    ticket_id: int,
    comment_id: int,
    body: CommentRequest,
    user: CurrentUser,
    db: DbSession,
) -> dict[str, Any]:
    ticket = get_visible_ticket(db, user, ticket_id)
    comment = _get_comment(db, ticket, comment_id)
    if comment.author_id != user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only the author can edit a comment"
        )
    _writable(ticket)
    comment.body = body.body
    db.commit()
    logger.info("Comment updated: id=%s ticket=%s", comment.id, ticket.id)
    return utils.resp(
        status.HTTP_200_OK, "success", "comment updated", comment_out(comment)
    )


@router.delete("/{comment_id}")
def delete_comment(
    ticket_id: int, comment_id: int, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    ticket = get_visible_ticket(db, user, ticket_id)
    comment = _get_comment(db, ticket, comment_id)
    if comment.author_id != user.id and not is_admin(user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Only the author or an admin can delete a comment",
        )
    _writable(ticket)
    db.delete(comment)
    db.commit()
    logger.info(
        "Comment deleted: id=%s ticket=%s by=%s", comment_id, ticket.id, user.id
    )
    return utils.resp(status.HTTP_200_OK, "success", "comment deleted")
