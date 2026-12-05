"""
List the roles a user can be given, so an admin can pick one when updating a
user's role (PATCH /api/users/{user_id}/role).
"""

from typing import Any

from fastapi import APIRouter, status

import app.api.utils as utils
from app.api.deps import AdminUser
from app.models import UserRole

router = APIRouter(prefix="/roles", tags=["roles"])

DESCRIPTIONS = {
    UserRole.CUSTOMER: "Files tickets and sees their own attachments",
    UserRole.SUPPORT: "Works on tickets and can open any attachment",
    UserRole.ADMIN: "Manages users, roles and teams",
}


@router.get("")
def list_roles(_: AdminUser) -> dict[str, Any]:
    roles = [
        {"name": role.value, "description": DESCRIPTIONS[role]}
        for role in UserRole
    ]
    return utils.resp(status.HTTP_200_OK, "success", "roles", roles)
