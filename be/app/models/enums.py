import enum

"""
Enum definitions for built-in user roles and ticket statuses.
"""


class UserRole(enum.StrEnum):
    """The built-in roles. Admins can add more through the roles endpoints."""

    CUSTOMER = "customer"
    SUPPORT = "support"
    ADMIN = "admin"


"""
Enum definition for ticket statuses.
"""


class TicketStatus(enum.StrEnum):
    PENDING = "pending"  # new: waiting for an admin to assign it
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    CLOSED = "closed"


"""
Enum definition for role statuses. Only active roles can be listed by
default and assigned to users.
"""


class RoleStatus(enum.StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


"""
Enum definition for team statuses. Only active teams can be assigned to users.
"""


class TeamStatus(enum.StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
