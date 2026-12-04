"""
File endpoints: upload attachments to Azure Blob Storage and get a
read-only SAS key to open them.
"""

import logging
import os
import uuid
from typing import Annotated, Any

from azure.core.exceptions import AzureError
from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status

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
    logger.exception("Blob storage request failed")
    return HTTPException(status.HTTP_502_BAD_GATEWAY, "File storage error")


@router.post("/postfile", status_code=status.HTTP_201_CREATED)
def post_file(
    user: CurrentUser, file: Annotated[UploadFile, File()]
) -> dict[str, Any]:
    """Upload an image, PDF or video. Returns the blob URL."""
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
    blob_name = f"{user.id}/{uuid.uuid4().hex}{ext}"
    try:
        url = storage.upload_blob(blob_name, file.file, expected)
    except (storage.StorageNotConfiguredError, AzureError) as exc:
        raise _storage_error(exc) from exc

    logger.info("File uploaded: user=%s blob=%s", user.id, blob_name)
    return utils.resp(
        status.HTTP_201_CREATED,
        "success",
        "file uploaded",
        {"url": url, "contentType": expected, "size": size},
    )


@router.get("/getsaskey")
def get_sas_key(
    user: CurrentUser,
    url: Annotated[str, Query(description="Blob URL returned by upload")],
) -> dict[str, Any]:
    """Return a short-lived read-only SAS key (and ready-to-open URL)."""
    try:
        blob_name = storage.blob_name_from_url(url)
        if blob_name is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid blob URL")

        # Customers may only open their own uploads; staff can open any.
        owner = blob_name.split("/", 1)[0]
        if user.role == UserRole.CUSTOMER and owner != str(user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Access denied")

        token, expires_at = storage.create_read_sas(blob_name)
    except storage.StorageNotConfiguredError as exc:
        raise _storage_error(exc) from exc

    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "sas key created",
        {
            "sasKey": token,
            "sasUrl": f"{url.split('?', 1)[0]}?{token}",
            "expiresAt": expires_at.isoformat(),
        },
    )
