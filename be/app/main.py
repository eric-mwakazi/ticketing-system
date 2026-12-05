import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import models  # noqa: F401  (registers tables with Base)
from app.api import (
    auth,
    comments,
    files,
    health,
    roles,
    teams,
    tickets,
    users,
)
from app.api.errors import register_exception_handlers
from app.database import (
    Base,
    SessionLocal,
    add_missing_columns,
    check_connection,
    engine,
)
from app.logging_config import setup_logging
from app.seed import seed_admin, seed_roles, seed_teams

"""
Main application entry point for the Ticketing System.
"""

setup_logging()

logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    check_connection()  # fail fast if DB is unreachable
    Base.metadata.create_all(bind=engine)
    add_missing_columns()  # new columns on tables that already exist
    with SessionLocal() as db:
        seed_roles(db)
        seed_teams(db)
        seed_admin(db)
    logger.info("Database connection OK")
    yield
    engine.dispose()


app = FastAPI(title="Ticketing System", lifespan=lifespan, docs_url="/")
register_exception_handlers(app)
app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(files.router, prefix="/api")
app.include_router(roles.router, prefix="/api")
app.include_router(teams.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(tickets.router, prefix="/api")
app.include_router(comments.router, prefix="/api")
