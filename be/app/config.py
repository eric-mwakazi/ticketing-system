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


settings = Settings()
