import os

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


settings = Settings()
