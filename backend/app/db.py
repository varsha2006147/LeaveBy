"""Database engine and session handling.

- engine: one per app; manages the connection pool to MySQL.
- SessionLocal: a factory that creates a Session (a unit of work) per request.
- get_db: a FastAPI dependency that opens a session for one request and
  always closes it afterwards, even if the request fails.
"""
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# pool_pre_ping checks a connection is alive before using it, which avoids
# "MySQL server has gone away" errors after the DB restarts.
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """All ORM models inherit from this. Alembic reads Base.metadata."""


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
