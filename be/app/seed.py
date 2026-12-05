"""
Initial data. Runs on every start and only fills what is missing, so anything
an admin has changed (teams renamed or deactivated, the admin's own details)
is never overwritten.
"""

import logging

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Role, RoleStatus, Team, User, UserRole
from app.security import hash_password

logger = logging.getLogger(__name__)

DEFAULT_TEAMS = ("frontend", "backend", "marketing", "finance")

BUILT_IN_ROLES = {
    UserRole.CUSTOMER: "Files tickets and sees their own attachments",
    UserRole.SUPPORT: "Works on tickets and can open any attachment",
    UserRole.ADMIN: "Manages users, roles and teams",
}


def seed_roles(db: Session) -> None:
    """Make sure the built-in roles exist, and fix old role values.

    The built-in roles are required by the code, so a missing one is always
    re-created and an inactive one is switched back on (unlike teams, which
    are only seeded into an empty table). Databases created before roles
    were editable stored them in capitals (CUSTOMER); they are converted to
    the lowercase role names.
    """
    existing = set(db.scalars(select(Role.name)))
    for role, description in BUILT_IN_ROLES.items():
        if role.value not in existing:
            db.add(
                Role(name=role.value, description=description, is_system=True)
            )
    db.flush()
    db.execute(
        update(Role)
        .where(Role.is_system.is_(True), Role.status != RoleStatus.ACTIVE)
        .values(status=RoleStatus.ACTIVE)
    )
    db.execute(
        update(User)
        .where(User.role != func.lower(User.role))
        .values(role=func.lower(User.role))
    )
    db.commit()


def seed_teams(db: Session) -> None:
    if db.scalar(select(Team.id).limit(1)) is not None:
        return
    db.add_all(Team(name=name) for name in DEFAULT_TEAMS)
    db.commit()
    logger.info("Seeded teams: %s", ", ".join(DEFAULT_TEAMS))


def seed_admin(db: Session) -> None:
    """Create the default admin from ADMIN_EMAIL / ADMIN_PASSWORD.

    Only creates a user when none has that email. An existing user is never
    promoted or changed, so signing up with the admin's email cannot be used
    to take the role, and a changed admin password is not reset on restart.
    """
    email = settings.admin_email.strip().lower()
    password = settings.admin_password

    if not email or not password:
        has_admin = db.scalar(
            select(User.id).where(User.role == UserRole.ADMIN.value).limit(1)
        )
        if has_admin is None:
            logger.warning(
                "No admin user exists. Set ADMIN_EMAIL and ADMIN_PASSWORD "
                "to create one on startup."
            )
        return

    try:
        TypeAdapter(EmailStr).validate_python(email)
    except ValidationError:
        logger.error("ADMIN_EMAIL is not a valid email; admin not created")
        return
    if len(password) < 8 or len(password.encode()) > 72:
        logger.error(
            "ADMIN_PASSWORD must be 8 to 72 bytes long; admin not created"
        )
        return

    if db.scalar(select(User.id).where(User.email == email)) is not None:
        return  # already exists; leave it alone

    db.add(
        User(
            name=settings.admin_name,
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN.value,
        )
    )
    try:
        db.commit()
    except IntegrityError:  # another instance created it at the same moment
        db.rollback()
        return
    logger.info("Created default admin user: %s", email)
