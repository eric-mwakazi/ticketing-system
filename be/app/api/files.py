"""
File endpoints: upload attachments to AWS S3 and get a short-lived
read-only (presigned) URL to open them.
"""

import logging
import os
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

import app.api.utils as utils
from app import storage
from app.api.deps import CurrentUser
from app.config import settings
from app.models import UserRole

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/files", tags=["files"])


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


class SasRequest(BaseModel):
    url: str = Field(description="Object URL returned by upload")


@router.post("/getsaskey")
def get_sas_key(user: CurrentUser, body: SasRequest) -> dict[str, Any]:
    """Return a short-lived read-only URL (presigned) for an uploaded file."""
    url = body.url
    try:
        key = storage.key_from_url(url)
        if key is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid file URL")

        # Only support and admin can open other people's uploads. Everyone
        # else, including any custom role, can open only their own.
        owner = key.split("/", 1)[0]
        staff = {UserRole.SUPPORT.value, UserRole.ADMIN.value}
        if user.role not in staff and owner != str(user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")

        sas_url, expires_at = storage.create_presigned_url(key)
    except (storage.StorageNotConfiguredError, *storage.STORAGE_ERRORS) as exc:
        raise _storage_error(exc) from exc

    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "sas url created",
        {"sasUrl": sas_url, "expiresAt": expires_at.isoformat()},
    )
