import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  (registers tables with Base)
from app.api import auth, files, health
from app.api.errors import register_exception_handlers
from app.database import Base, check_connection, engine
from app.logging_config import setup_logging

"""
Main application entry point for the Ticketing System.
"""

setup_logging()

logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    check_connection()  # fail fast if DB is unreachable
    Base.metadata.create_all(bind=engine)
    logger.info("Database connection OK")
    yield
    engine.dispose()


app = FastAPI(title="Ticketing System", lifespan=lifespan, docs_url="/")
register_exception_handlers(app)
app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(files.router, prefix="/api")
