import logging
from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

"""
Database setup and utility functions.
"""


class Base(DeclarativeBase):
    pass


"""Get a database session."""


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


"""Check database connection."""


def check_connection() -> None:
    """Raise if the database is unreachable."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


def add_missing_columns(bind: Engine | None = None) -> None:
    """Add columns that were introduced after a table was first created.

    Base.metadata.create_all() only creates missing tables. This covers the
    simple additive case (a new column that is nullable or has a server
    default) so an existing database keeps working without a migration tool.
    Anything more (renames, type changes, drops) still needs Alembic.
    """
    target = bind or engine
    inspector = inspect(target)
    quote = target.dialect.identifier_preparer.quote
    with target.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not inspector.has_table(table.name):
                continue
            existing = {c["name"] for c in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing:
                    continue
                default = column.server_default
                if not column.nullable and default is None:
                    logger.warning(
                        "Cannot add required column %s.%s without a default",
                        table.name,
                        column.name,
                    )
                    continue
                sql = (
                    f"ALTER TABLE {quote(table.name)} "
                    f"ADD COLUMN {quote(column.name)} "
                    f"{column.type.compile(dialect=target.dialect)}"
                )
                if default is not None:
                    arg = default.arg  # type: ignore[attr-defined]
                    sql += f" DEFAULT {getattr(arg, 'text', arg)}"
                if not column.nullable:
                    sql += " NOT NULL"
                conn.execute(text(sql))
                logger.info("Added column %s.%s", table.name, column.name)
