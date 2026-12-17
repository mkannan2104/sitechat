"""Database engine, sessions and schema entry point.

SQLite (WAL) is the default so the API and worker processes can share one file; PostgreSQL is used when
CHATBOT_AI_DATABASE_URL is set (postgresql+psycopg://...). The schema is owned by the Alembic migrations in
chatbot_ai/platform/migrations - tables are never created or altered with create_all() at runtime.
"""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator
from sqlalchemy import Engine, MetaData, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool
from ..config import settings

# Deterministic constraint/index names on every backend, so migrations can address them by name.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)      # stored as naive UTC everywhere


DATABASE_URL = settings.database_url or f"sqlite:///{settings.data_dir / 'platform.db'}"


def is_sqlite(url_or_engine) -> bool:
    url = url_or_engine.url if isinstance(url_or_engine, Engine) else make_url(str(url_or_engine))
    return url.get_backend_name() == "sqlite"


def make_engine(url: str | None = None, *, for_migrations: bool = False) -> Engine:
    """Create an engine with the settings this application relies on.

    App engines: SQLite gets WAL, foreign keys ON and a 30 s busy timeout; PostgreSQL gets a bounded,
    pre-pinged, recycled pool and a statement timeout.
    Migration engines: no pooling; on SQLite foreign keys are OFF (table rebuilds would otherwise fire
    ON DELETE CASCADE) and every migration runs inside one BEGIN IMMEDIATE transaction, so an upgrade
    is all-or-nothing and holds the write lock from the start.
    """
    url = url or DATABASE_URL
    if is_sqlite(url):
        eng = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30},
                            **({"poolclass": NullPool} if for_migrations else {}))

        @event.listens_for(eng, "connect")
        def _sqlite_connect(dbapi_conn, _):
            if for_migrations:
                dbapi_conn.isolation_level = None            # we issue BEGIN ourselves (see "begin" below)
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")          # safe with WAL; fsync at checkpoints
            cur.execute("PRAGMA busy_timeout=30000")
            cur.execute(f"PRAGMA foreign_keys={'OFF' if for_migrations else 'ON'}")
            cur.close()

        if for_migrations:
            @event.listens_for(eng, "begin")
            def _sqlite_begin(conn):
                conn.exec_driver_sql("BEGIN IMMEDIATE")
        return eng

    if for_migrations:
        return create_engine(url, poolclass=NullPool, connect_args={"connect_timeout": 10})
    return create_engine(
        url, pool_pre_ping=True, pool_size=settings.db_pool_size, max_overflow=settings.db_max_overflow,
        pool_recycle=1800, pool_timeout=30,
        connect_args={"connect_timeout": 10, "application_name": "chatbot-ai",
                      "options": f"-c statement_timeout={settings.db_statement_timeout_ms}"})


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db() -> None:
    """Bring the schema to the latest migration (or verify it, when auto-migrate is off). Called at process start."""
    from .schema import ensure_schema
    ensure_schema()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Unit of work: commit on success, roll back on any error, always close."""
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except BaseException:
        s.rollback()
        raise
    finally:
        s.close()


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request; anything not committed by the endpoint is rolled back."""
    s = SessionLocal()
    try:
        yield s
    except BaseException:
        s.rollback()
        raise
    finally:
        s.close()
