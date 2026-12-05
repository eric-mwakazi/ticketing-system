"""Vercel entrypoint. Vercel looks for a FastAPI object named `app` here."""

from app.main import app

__all__ = ["app"]
