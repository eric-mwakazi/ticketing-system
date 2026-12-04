"""
Azure Blob Storage helpers: upload a file and create read-only SAS URLs.
"""

import contextlib
import logging
import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import BinaryIO
from urllib.parse import unquote

import requests
from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import (
    BlobSasPermissions,
    BlobServiceClient,
    ContentSettings,
    generate_blob_sas,
)

from app.api.utils import read_keyVault

logger = logging.getLogger(__name__)

# extension -> required content type
ALLOWED_TYPES: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
}


class StorageNotConfiguredError(RuntimeError):
    """Blob settings could not be loaded from Key Vault."""


@dataclass(frozen=True)
class BlobConfig:
    url: str
    account_name: str
    account_key: str
    container: str
    sas_expire_minutes: int


_SECRET_NAMES = (
    "BLOB_STORAGE_URL",
    "BLOB_ACCOUNT_NAME",
    "BLOB_ACCOUNT_KEY",
    "BLOB_CONTAINER",
    "BLOB_SAS_EXPIRE_MINUTES",
)
_cached_config: BlobConfig | None = None


_DEFAULTS = {
    "BLOB_CONTAINER": "attachments",
    "BLOB_SAS_EXPIRE_MINUTES": "15",
}


def _read_secret(name: str) -> str:
    """Key Vault first, then the environment, then the built-in default."""
    value = ""
    if os.getenv("AZURE_KEY_VAULT_NAME"):
        try:
            value = read_keyVault(name)
        except requests.RequestException:
            logger.exception("Key Vault request failed for %s", name)
    return value or os.getenv(name) or _DEFAULTS.get(name, "")


def _config() -> BlobConfig:
    """Load all blob settings (cached once complete).

    Raises StorageNotConfiguredError if any value is missing; callers turn
    that into an error response. The server itself keeps running.
    """
    global _cached_config  # noqa: PLW0603
    if _cached_config is not None:
        return _cached_config

    values = {name: _read_secret(name) for name in _SECRET_NAMES}
    missing = [n.replace("_", "-") for n, v in values.items() if not v]
    if missing:
        raise StorageNotConfiguredError(
            "Missing in Key Vault or environment: " + ", ".join(missing)
        )
    try:
        expire = int(values["BLOB_SAS_EXPIRE_MINUTES"])
    except ValueError:
        raise StorageNotConfiguredError(
            "BLOB-SAS-EXPIRE-MINUTES must be a number"
        ) from None

    _cached_config = BlobConfig(
        url=values["BLOB_STORAGE_URL"].rstrip("/"),
        account_name=values["BLOB_ACCOUNT_NAME"],
        account_key=values["BLOB_ACCOUNT_KEY"],
        container=values["BLOB_CONTAINER"],
        sas_expire_minutes=expire,
    )
    return _cached_config


def _service(cfg: BlobConfig) -> BlobServiceClient:
    return BlobServiceClient(
        account_url=cfg.url,
        credential={
            "account_name": cfg.account_name,
            "account_key": cfg.account_key,
        },
    )


def upload_blob(blob_name: str, data: BinaryIO, content_type: str) -> str:
    """Upload and return the blob URL (without a SAS token)."""
    cfg = _config()
    container = _service(cfg).get_container_client(cfg.container)
    with contextlib.suppress(ResourceExistsError):
        container.create_container()
    blob = container.get_blob_client(blob_name)
    blob.upload_blob(
        data,
        overwrite=False,
        content_settings=ContentSettings(content_type=content_type),
    )
    return str(blob.url)


def blob_name_from_url(url: str) -> str | None:
    """Return the blob name if the URL points into our container."""
    cfg = _config()
    prefix = f"{cfg.url}/{cfg.container}/"
    if not url.startswith(prefix):
        return None
    name = unquote(url[len(prefix) :].split("?", 1)[0])
    if not name or ".." in name.split("/"):
        return None
    return name


def create_read_sas(blob_name: str) -> tuple[str, datetime]:
    """Return a read-only SAS token and its expiry for one blob."""
    cfg = _config()
    expires_at = datetime.now(UTC) + timedelta(minutes=cfg.sas_expire_minutes)
    token = generate_blob_sas(
        account_name=cfg.account_name,
        container_name=cfg.container,
        blob_name=blob_name,
        account_key=cfg.account_key,
        permission=BlobSasPermissions(read=True),
        expiry=expires_at,
    )
    return token, expires_at
