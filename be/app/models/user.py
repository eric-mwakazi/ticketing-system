from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.ticket import Ticket

"""
User model.
"""


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    # Name of a row in the roles table (lowercase), e.g. "customer".
    role: Mapped[str] = mapped_column(
        String(20), default=UserRole.CUSTOMER.value, index=True
    )
    # Only meaningful for support users; used when picking an assignee.
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    # False when an admin has disabled the account: no login, no requests.
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )
    # Part of every token. Bumped to end all sessions at once (password
    # reset by an admin, account disabled).
    token_version: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0")
    )
    # Ids of the teams this user belongs to (at most 4). Kept as a JSON list;
    # team ids are never reused because teams are deactivated, not deleted.
    teams: Mapped[list[int]] = mapped_column(
        JSON, default=list, server_default=text("'[]'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    created_tickets: Mapped[list["Ticket"]] = relationship(
        back_populates="creator", foreign_keys="Ticket.created_by_id"
    )
    assigned_tickets: Mapped[list["Ticket"]] = relationship(
        back_populates="assignee", foreign_keys="Ticket.assigned_to_id"
    )
