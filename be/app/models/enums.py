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


"""
Enum definition for the kinds of notification a user can receive.
"""


class NotificationType(enum.StrEnum):
    NEW_TICKET = "new_ticket"  # to admins: a ticket is waiting to be assigned
    ASSIGNED = "assigned"  # to the creator: their ticket was assigned
    ASSIGNED_TO_YOU = "assigned_to_you"  # to the assignee
    STATUS_CHANGED = "status_changed"
    COMMENT = "comment"
    CLOSED = "closed"  # to the assignee: the creator closed the ticket
