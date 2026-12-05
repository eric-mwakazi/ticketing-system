import os
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()

"""
Application configuration settings.
"""


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _flag(names: tuple[str, ...], default: bool) -> bool:
    """Read a true/false setting. A typo is an error, not a silent default."""
    for name in names:
        raw = os.getenv(name)
        if raw is None or not raw.strip():
            continue
        value = raw.strip().lower()
        if value in ("1", "true", "yes", "on"):
            return True
        if value in ("0", "false", "no", "off"):
            return False
        raise RuntimeError(f"{name} must be true or false, not {raw!r}")
    return default


def _local_file_url(use_aws: bool) -> str:
    """URL template for files kept on this server, e.g.
    http://localhost:8000/files/<filepath>, or just the base
    http://localhost:8000/files/. The backend serves /files/, so the path
    part has to be exactly that; the host part is free."""
    # Quotes pasted into a hosting dashboard are not part of the URL.
    raw = os.getenv("AWS_LOCAL_S3", "").strip().strip("\"'").strip()
    template = raw or "/files/<filepath>"
    if use_aws:
        return template  # not used, so not checked
    placeholder = "<filepath>"
    # A base URL like https://host/files/ means "<filepath> goes at the end".
    if placeholder not in template:
        template = template.rstrip("/") + "/" + placeholder
    if template.count(placeholder) != 1 or not template.endswith(placeholder):
        raise RuntimeError(
            "AWS_LOCAL_S3 must end with <filepath>, for example "
            "http://localhost:8000/files/<filepath>"
        )
    if urlparse(template.replace(placeholder, "x")).path != "/files/x":
        raise RuntimeError(
            "AWS_LOCAL_S3 must serve files from /files/, for example "
            f"https://your-host/files/ (got {raw!r})"
        )
    return template


class Settings:
    app_host: str = os.getenv("APP_HOST", "0.0.0.0")  # noqa: S104
    app_port: int = int(os.getenv("APP_PORT", "8000"))
    database_url: str = _required("DATABASE_URL")
    jwt_secret: str = _required("JWT_SECRET")
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

    # Default admin, created on startup when no user has this email. There is
    # deliberately no default password: if these are not set, none is created.
    admin_email: str = os.getenv("ADMIN_EMAIL", "")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "")
    admin_name: str = os.getenv("ADMIN_NAME", "Administrator")

    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "100"))

    # true: files go to AWS S3 and settings come from SSM Parameter Store.
    # false: files are kept on this server and nothing talks to AWS.
    use_aws_s3_and_ssm: bool = _flag(
        ("USE_AWS_S3_AND_SSMs", "USE_AWS_S3_AND_SSMS"), True
    )
    # Used when use_aws_s3_and_ssm is false.
    aws_local_s3: str = _local_file_url(use_aws_s3_and_ssm)
    # IN_VERCEL=true: files go to /tmp/uploads, the only writable path on
    # Vercel. Otherwise LOCAL_UPLOAD_DIR, default "uploads". AWS_LOCAL_S3
    # (above) sets the URL they are served from.
    in_vercel: bool = _flag(("IN_VERCEL",), False)
    local_upload_dir: str = (
        "/tmp/uploads"  # noqa: S108
        if in_vercel
        else os.getenv("LOCAL_UPLOAD_DIR", "uploads")
    )
    local_url_expire_minutes: int = int(
        os.getenv("LOCAL_URL_EXPIRE_MINUTES", "15")
    )


settings = Settings()
