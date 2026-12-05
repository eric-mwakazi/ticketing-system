from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.enums import RoleStatus

"""
Role model. A user's role is stored on the user by name (users.role).

The built-in roles (customer, support, admin) are marked is_system: the code
gives them special permissions, so they cannot be renamed. Any role an admin
adds is a label that carries customer-level access until the code grants it
more.
"""

# users.role is VARCHAR(20) in databases created before roles became editable,
# so role names are limited to that length.
ROLE_NAME_MAX_LENGTH = 20


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(
        String(ROLE_NAME_MAX_LENGTH), unique=True, index=True
    )
    description: Mapped[str | None] = mapped_column(String(255), default=None)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    # Only active roles are listed by default and can be assigned.
    # Built-in roles are always active.
    status: Mapped[RoleStatus] = mapped_column(
        Enum(RoleStatus, native_enum=False, length=20),
        default=RoleStatus.ACTIVE,
        server_default=text("'ACTIVE'"),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
