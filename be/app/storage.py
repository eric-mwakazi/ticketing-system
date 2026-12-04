"""
AWS S3 helpers: upload a file and create presigned read URLs.

Settings are read from AWS Systems Manager Parameter Store (when
SSM_PARAMETER_PREFIX is set), then from the environment, then defaults.
AWS credentials for S3 come from the standard boto3 chain (IAM role,
AWS_* env vars, ~/.aws) unless S3_ACCESS_KEY_ID / S3_SECRET_ACCESS_KEY
are provided.
"""

import logging
import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, BinaryIO
from urllib.parse import unquote

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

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

STORAGE_ERRORS = (BotoCoreError, ClientError)


class StorageNotConfiguredError(RuntimeError):
    """S3 settings could not be loaded."""


@dataclass(frozen=True)
class S3Config:
    bucket: str
    url_prefix: str
    presign_expire_minutes: int
    client: Any


_SETTING_NAMES = (
    "S3_BUCKET",
    "S3_REGION",
    "S3_PRESIGN_EXPIRE_MINUTES",
    "S3_ENDPOINT_URL",
    "S3_ACCESS_KEY_ID",
    "S3_SECRET_ACCESS_KEY",
)
_DEFAULTS = {"S3_PRESIGN_EXPIRE_MINUTES": "15"}
_cached_config: S3Config | None = None


def _bootstrap_region() -> str | None:
    return os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION")


def _from_parameter_store() -> dict[str, str]:
    """Fetch all settings in one call. Returns {} if not set up or failing."""
    prefix = os.getenv("SSM_PARAMETER_PREFIX")
    if not prefix:
        return {}
    if not prefix.endswith("/"):
        prefix += "/"
    try:
        ssm = boto3.client("ssm", region_name=_bootstrap_region())
        result = ssm.get_parameters(
            Names=[prefix + n for n in _SETTING_NAMES], WithDecryption=True
        )
    except STORAGE_ERRORS:
        logger.exception("Parameter Store request failed")
        return {}
    return {p["Name"][len(prefix) :]: p["Value"] for p in result["Parameters"]}


def _config() -> S3Config:
    """Load settings (cached once complete).

    Raises StorageNotConfiguredError if something required is missing;
    callers turn that into an error response and the server keeps running.
    """
    global _cached_config  # noqa: PLW0603
    if _cached_config is not None:
        return _cached_config

    stored = _from_parameter_store()

    def get(name: str) -> str:
        return stored.get(name) or os.getenv(name) or _DEFAULTS.get(name, "")

    bucket = get("S3_BUCKET")
    region = get("S3_REGION") or _bootstrap_region() or ""
    missing = [
        n for n, v in (("S3_BUCKET", bucket), ("S3_REGION", region)) if not v
    ]
    if missing:
        raise StorageNotConfiguredError(
            "Missing in Parameter Store or environment: " + ", ".join(missing)
        )
    try:
        expire = int(get("S3_PRESIGN_EXPIRE_MINUTES"))
    except ValueError:
        raise StorageNotConfiguredError(
            "S3_PRESIGN_EXPIRE_MINUTES must be a number"
        ) from None

    endpoint = get("S3_ENDPOINT_URL")
    access_key = get("S3_ACCESS_KEY_ID")
    secret_key = get("S3_SECRET_ACCESS_KEY")
    both_keys = bool(access_key and secret_key)
    client = boto3.client(
        "s3",
        region_name=region,
        endpoint_url=endpoint or None,
        aws_access_key_id=access_key if both_keys else None,
        aws_secret_access_key=secret_key if both_keys else None,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path" if endpoint else "virtual"},
        ),
    )
    url_prefix = (
        f"{endpoint.rstrip('/')}/{bucket}/"
        if endpoint
        else f"https://{bucket}.s3.{region}.amazonaws.com/"
    )
    _cached_config = S3Config(bucket, url_prefix, expire, client)
    return _cached_config


def upload_file(key: str, data: BinaryIO, content_type: str) -> str:
    """Upload and return the object URL (not readable without a presign)."""
    cfg = _config()
    cfg.client.upload_fileobj(
        data, cfg.bucket, key, ExtraArgs={"ContentType": content_type}
    )
    return cfg.url_prefix + key


def key_from_url(url: str) -> str | None:
    """Return the object key if the URL points into our bucket."""
    prefix = _config().url_prefix
    if not url.startswith(prefix):
        return None
    key = unquote(url[len(prefix) :].split("?", 1)[0])
    if not key or ".." in key.split("/"):
        return None
    return key


def create_presigned_url(key: str) -> tuple[str, datetime]:
    """Return a short-lived read-only URL for one object and its expiry."""
    cfg = _config()
    expires_at = datetime.now(UTC) + timedelta(
        minutes=cfg.presign_expire_minutes
    )
    url = cfg.client.generate_presigned_url(
        "get_object",
        Params={"Bucket": cfg.bucket, "Key": key},
        ExpiresIn=cfg.presign_expire_minutes * 60,
    )
    return str(url), expires_at
