"""
File storage: upload a file and create short-lived read URLs.

Two backends, chosen by USE_AWS_S3_AND_SSMs:

- true (default): AWS S3. Settings are read from AWS Systems Manager
  Parameter Store (when
  SSM_PARAMETER_PREFIX is set), then from the environment, then defaults.
AWS credentials for S3 come from the standard boto3 chain (IAM role,
AWS_* env vars, ~/.aws) unless S3_ACCESS_KEY_ID / S3_SECRET_ACCESS_KEY
are provided.
- false: the server's own disk (LOCAL_UPLOAD_DIR). Nothing talks to AWS. The
  backend serves the files at /files/<filepath> and only to links that carry a
  valid, unexpired signature, the same idea as an S3 presigned URL.
"""

import hashlib
import hmac
import logging
import os
import shutil
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, BinaryIO
from urllib.parse import quote, unquote, urlparse

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.config import settings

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

STORAGE_ERRORS = (BotoCoreError, ClientError, OSError)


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
    if use_local():
        return _local_upload(key, data)
    cfg = _config()
    cfg.client.upload_fileobj(
        data, cfg.bucket, key, ExtraArgs={"ContentType": content_type}
    )
    return cfg.url_prefix + key


def key_from_url(url: str) -> str | None:
    """Return the object key if the URL points at one of our files."""
    if use_local():
        return _local_key_from_url(url)
    prefix = _config().url_prefix
    if not url.startswith(prefix):
        return None
    key = unquote(url[len(prefix) :].split("?", 1)[0])
    if not key or ".." in key.split("/"):
        return None
    return key


def object_url(key: str) -> str:
    """The stable URL stored for a file (not readable without a presign)."""
    if use_local():
        return settings.aws_local_s3.replace(_PLACEHOLDER, quote(key))
    return _config().url_prefix + key


def create_presigned_url(key: str, base_url: str = "") -> tuple[str, datetime]:
    """Return a short-lived read-only URL for one file and its expiry.

    `base_url` (this server's address) is only used to complete a relative
    local URL; S3 URLs are always complete.
    """
    if use_local():
        return _local_presigned_url(key, base_url)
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


# ---------------------------------------------------------------------------
# Local disk (USE_AWS_S3_AND_SSMs=false)
# ---------------------------------------------------------------------------

LOCAL_ROUTE = "/files/"
_PLACEHOLDER = "<filepath>"


def use_local() -> bool:
    return not settings.use_aws_s3_and_ssm


def clean_key(raw: str) -> str | None:
    """A safe relative path, or None (no .., no leading slash, no oddities)."""
    key = unquote(raw)
    if (
        not key
        or key.startswith("/")
        or "\\" in key
        or "\x00" in key
        or ".." in key.split("/")
    ):
        return None
    return key


def local_file_path(key: str) -> Path | None:
    """Where the file lives on disk, only if it is inside the upload folder."""
    root = Path(settings.local_upload_dir).expanduser().resolve()
    path = (root / key).resolve()
    return path if path != root and path.is_relative_to(root) else None


def _local_upload(key: str, data: BinaryIO) -> str:
    path = local_file_path(key)
    if path is None:
        raise OSError("Invalid file path")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:  # "x": never overwrite an existing file
        shutil.copyfileobj(data, out)
    return object_url(key)


def _local_key_from_url(url: str) -> str | None:
    # Only the path matters, so the same file is found whether the link says
    # localhost, 127.0.0.1 or a public name.
    path = urlparse(url).path
    if not path.startswith(LOCAL_ROUTE):
        return None
    return clean_key(path[len(LOCAL_ROUTE) :])


def _signing_key() -> bytes:
    # Derived from the app secret, but separate from the login-token key.
    return hashlib.sha256(
        b"local-file-links:" + settings.jwt_secret.encode()
    ).digest()


def _signature(key: str, expires: int) -> str:
    message = f"{key}\n{expires}".encode()
    return hmac.new(_signing_key(), message, hashlib.sha256).hexdigest()


def verify_local_link(key: str, expires: int, signature: str) -> bool:
    """Is this a link we signed for this file, and has it not expired?"""
    if expires < int(time.time()):
        return False
    return hmac.compare_digest(_signature(key, expires), signature)


def _local_presigned_url(key: str, base_url: str) -> tuple[str, datetime]:
    expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.local_url_expire_minutes
    )
    expires = int(expires_at.timestamp())
    link = f"{object_url(key)}?expires={expires}&sig={_signature(key, expires)}"
    if link.startswith("/"):
        link = base_url.rstrip("/") + link
    return link, expires_at
