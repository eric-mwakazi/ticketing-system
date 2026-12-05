"""
File endpoints: upload attachments and get a short-lived read-only URL to
open them.

With USE_AWS_S3_AND_SSMs=true (default) files live in AWS S3 and the URL is an
S3 presigned URL. With false they live on this server's disk and the URL points
at GET /files/<filepath>, which only answers links carrying a valid signature.
"""

import logging
import os
import uuid
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_, select

import app.api.utils as utils
from app import storage
from app.api.deps import CurrentUser, DbSession
from app.config import settings
from app.models import Ticket, TicketAttachment, User, UserRole

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/files", tags=["files"])

# Serves local files at /files/<filepath> (no /api prefix, so the link can be
# opened straight in a browser). Registered separately in main.py.
local_router = APIRouter(tags=["files"])


def _storage_error(exc: Exception) -> HTTPException:
    if isinstance(exc, storage.StorageNotConfiguredError):
        return HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"File storage is not configured. {exc}",
        )
    logger.exception("S3 request failed")
    return HTTPException(status.HTTP_502_BAD_GATEWAY, "File storage error")


@router.post("/postfile", status_code=status.HTTP_201_CREATED)
def post_file(
    user: CurrentUser, file: Annotated[UploadFile, File()]
) -> dict[str, Any]:
    """Upload an image, PDF or video. Returns the object URL."""
    ext = os.path.splitext(file.filename or "")[1].lower()
    expected = storage.ALLOWED_TYPES.get(ext)
    if expected is None or file.content_type != expected:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Only images (jpg, png, gif, webp), pdf and videos "
            "(mp4, webm, mov) are allowed",
        )

    file.file.seek(0, os.SEEK_END)
    size = file.file.tell()
    file.file.seek(0)
    if size == 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is empty")
    if size > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"File exceeds {settings.max_upload_mb} MB",
        )

    # Prefix with the uploader's id so access can be checked later.
    key = f"{user.id}/{uuid.uuid4().hex}{ext}"
    try:
        url = storage.upload_file(key, file.file, expected)
    except (
        storage.StorageNotConfiguredError,
        *storage.STORAGE_ERRORS,
    ) as exc:
        raise _storage_error(exc) from exc

    logger.info("File uploaded: user=%s key=%s", user.id, key)
    return utils.resp(
        status.HTTP_201_CREATED,
        "success",
        "file uploaded",
        {"url": url, "contentType": expected, "size": size},
    )


def _on_my_ticket(db: DbSession, user: User, key: str) -> bool:
    """Is this file attached to a ticket the user created or is assigned?"""
    found = db.scalar(
        select(TicketAttachment.id)
        .join(Ticket, Ticket.id == TicketAttachment.ticket_id)
        .where(
            TicketAttachment.url == storage.object_url(key),
            or_(
                Ticket.created_by_id == user.id,
                Ticket.assigned_to_id == user.id,
            ),
        )
        .limit(1)
    )
    return found is not None


class SasRequest(BaseModel):
    url: str = Field(description="Object URL returned by upload")


@router.post("/getsaskey")
def get_sas_key(
    user: CurrentUser, body: SasRequest, db: DbSession, request: Request
) -> dict[str, Any]:
    """Return a short-lived read-only URL (presigned) for an uploaded file."""
    url = body.url
    try:
        key = storage.key_from_url(url)
        if key is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid file URL")

        # Allowed: your own uploads, anything for support and admin, and
        # files attached to a ticket you created or are assigned to.
        # Any other role, including custom ones, gets nothing else.
        owner = key.split("/", 1)[0]
        staff = {UserRole.SUPPORT.value, UserRole.ADMIN.value}
        if (
            user.role not in staff
            and owner != str(user.id)
            and not _on_my_ticket(db, user, key)
        ):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")

        sas_url, expires_at = storage.create_presigned_url(
            key, str(request.base_url)
        )
    except (storage.StorageNotConfiguredError, *storage.STORAGE_ERRORS) as exc:
        raise _storage_error(exc) from exc

    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "sas url created",
        {"sasUrl": sas_url, "expiresAt": expires_at.isoformat()},
    )


@local_router.get("/files/{filepath:path}")
def read_local_file(
    filepath: str, expires: int = 0, sig: str = ""
) -> FileResponse:
    """Download a file kept on this server. Needs a link from getsaskey.

    The signature in the link is the permission check: it proves the backend
    handed this link to someone allowed to see the file, and it stops working
    when `expires` passes. Only used when USE_AWS_S3_AND_SSMs=false.
    """
    if not storage.use_local():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    key = storage.clean_key(filepath)
    if key is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    if not storage.verify_local_link(key, expires, sig):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "This link is invalid or has expired"
        )
    path = storage.local_file_path(key)
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")

    # Only types we allow on upload are shown in the browser, and always with
    # the type we decide from the extension, never one the file claims.
    media_type = storage.ALLOWED_TYPES.get(path.suffix.lower())
    return FileResponse(
        path,
        media_type=media_type or "application/octet-stream",
        filename=path.name,
        content_disposition_type="inline" if media_type else "attachment",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        },
    )
