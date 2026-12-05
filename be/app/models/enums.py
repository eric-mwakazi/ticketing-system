import enum

"""
Enum definitions for user roles and ticket statuses.
"""


class UserRole(enum.StrEnum):
    CUSTOMER = "customer"
    SUPPORT = "support"
    ADMIN = "admin"


"""
Enum definition for ticket statuses.
"""


class TicketStatus(enum.StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    CLOSED = "closed"


"""
Enum definition for team statuses. Only active teams can be assigned to users.
"""


class TeamStatus(enum.StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
