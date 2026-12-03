import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import health
from app.database import Base, check_connection, engine
from app.logging_config import setup_logging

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
app.include_router(health.router, prefix="/api")
