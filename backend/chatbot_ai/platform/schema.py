"""Schema management on top of Alembic: upgrade, adopt pre-migration databases, verify, back up.

Every process calls ensure_schema() at start. With CHATBOT_AI_DB_AUTO_MIGRATE=true (default) it applies pending
migrations; otherwise it refuses to start on an out-of-date schema. Concurrent starts (API + worker) are
serialised with a lock, and on SQLite the whole upgrade is one transaction preceded by an online backup.
"""
from __future__ import annotations
import fcntl, logging, sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect, text
from sqlalchemy.engine import make_url
from ..config import settings
from .db import DATABASE_URL, Base, is_sqlite, make_engine

log = logging.getLogger("chatbot_ai.db")
MIGRATIONS_DIR = Path(__file__).with_name("migrations")
APP_TABLES = {"users", "otp_codes", "auth_sessions", "chatbots", "crawl_executions", "pages", "conversations",
              "messages", "conversion_events", "notifications", "rate_hits"}
BASELINE, RETRY_COLUMNS = "0001_initial", "0002_notification_retry"
_PG_LOCK_KEY = 0x43484154424F54       # arbitrary constant: pg_advisory_lock id for migrations


class SchemaError(RuntimeError):
    pass


def alembic_config(url: str | None = None) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    cfg.set_main_option("sqlalchemy.url", (url or DATABASE_URL).replace("%", "%%"))
    return cfg


def head_revision() -> str:
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def current_revision(engine: Engine) -> str | None:
    with engine.connect() as conn:
        return MigrationContext.configure(conn).get_current_revision()


def _run(cfg: Config, engine: Engine, fn, *args) -> None:
    """Run an alembic command on one connection inside one transaction (all-or-nothing)."""
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        try:
            fn(cfg, *args)
        finally:
            cfg.attributes.pop("connection", None)


@contextmanager
def migration_lock(engine: Engine) -> Iterator[None]:
    """Serialise schema changes across processes (API and worker may start at the same moment)."""
    if is_sqlite(engine):
        db_path = make_url(str(engine.url)).database or "memory"
        lock_path = Path(f"{db_path}.migrate.lock") if db_path != "memory" else settings.run_dir / "db-migrate.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with open(lock_path, "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)
    elif engine.dialect.name == "postgresql":
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.execute(text("SELECT pg_advisory_lock(:k)"), {"k": _PG_LOCK_KEY})
            try:
                yield
            finally:
                conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": _PG_LOCK_KEY})
    else:
        yield


def adopt_legacy(engine: Engine, cfg: Config) -> str | None:
    """A database created by create_all() before migrations existed has the tables but no alembic_version.
    Stamp the revision its schema matches so the remaining migrations apply on top. Returns that revision."""
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    if "alembic_version" in tables or not (tables & APP_TABLES):
        return None
    missing = APP_TABLES - tables
    if missing:
        raise SchemaError(f"database has some application tables but not {sorted(missing)}; refusing to guess its version")
    if not is_sqlite(engine):
        raise SchemaError("database has application tables but no migration history. Stamp the matching revision with "
                          "`chatbot-ai db stamp <revision>` after checking the schema, then run `chatbot-ai db upgrade`.")
    cols = {c["name"] for c in insp.get_columns("notifications")}
    rev = RETRY_COLUMNS if {"attempts", "next_attempt_at", "text_body", "html_body"} <= cols else BASELINE
    _run(cfg, engine, command.stamp, rev)
    log.warning("adopted existing database without migration history at revision %s", rev)
    return rev


def backup_sqlite(engine: Engine, label: str) -> Path | None:
    """Consistent online copy (sqlite3 backup API; safe while other processes use the database)."""
    db_path = make_url(str(engine.url)).database
    if not db_path or db_path == ":memory:" or not Path(db_path).exists():
        return None
    out_dir = Path(db_path).parent / "backups"
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{Path(db_path).stem}-{datetime.now():%Y%m%d-%H%M%S}-{label}.db"
    src, dst = sqlite3.connect(db_path), sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close(); src.close()
    for old in sorted(out_dir.glob(f"{Path(db_path).stem}-*.db"))[:-max(settings.db_backup_keep, 1)]:
        old.unlink(missing_ok=True)
    return dest


def upgrade(url: str | None = None, target: str = "head", *, backup: bool = True) -> dict:
    """Apply pending migrations. Returns {"from", "to", "adopted", "backup"}."""
    url = url or DATABASE_URL
    engine = make_engine(url, for_migrations=True)
    cfg = alembic_config(url)
    try:
        with migration_lock(engine):
            adopted = adopt_legacy(engine, cfg)
            before = current_revision(engine)
            want = ScriptDirectory.from_config(cfg).get_revision(target).revision if target != "head" else head_revision()
            result = {"from": before, "to": before, "adopted": adopted, "backup": None}
            if before == want:
                return result
            if backup and before is not None and is_sqlite(engine):
                result["backup"] = str(backup_sqlite(engine, f"before-{want}"))
            log.info("migrating database %s -> %s", before or "empty", want)
            _run(cfg, engine, command.upgrade, target)
            if is_sqlite(engine):
                with engine.connect() as conn:
                    bad = conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                if bad:
                    raise SchemaError(f"foreign key violations after migration: {bad[:5]}")
            result["to"] = current_revision(engine)
            return result
    finally:
        engine.dispose()


def downgrade(target: str, url: str | None = None, *, backup: bool = True) -> dict:
    url = url or DATABASE_URL
    engine = make_engine(url, for_migrations=True)
    cfg = alembic_config(url)
    try:
        with migration_lock(engine):
            before = current_revision(engine)
            path = str(backup_sqlite(engine, f"before-downgrade-{target}")) if backup and is_sqlite(engine) else None
            _run(cfg, engine, command.downgrade, target)
            return {"from": before, "to": current_revision(engine), "backup": path}
    finally:
        engine.dispose()


def stamp(revision: str, url: str | None = None) -> None:
    url = url or DATABASE_URL
    engine = make_engine(url, for_migrations=True)
    try:
        with migration_lock(engine):
            _run(alembic_config(url), engine, command.stamp, revision)
    finally:
        engine.dispose()


def drift(url: str | None = None) -> list:
    """Differences between the models and the live schema (empty = migrations and models agree)."""
    from . import models  # noqa: F401  (register every table before comparing)
    engine = make_engine(url or DATABASE_URL, for_migrations=True)
    try:
        with engine.connect() as conn:
            ctx = MigrationContext.configure(conn, opts={"compare_type": True, "compare_server_default": True})
            return [d for d in compare_metadata(ctx, Base.metadata)
                    if not (isinstance(d, tuple) and d and d[0] == "remove_table" and d[1].name == "alembic_version")]
    finally:
        engine.dispose()


def status(url: str | None = None) -> dict:
    engine = make_engine(url or DATABASE_URL, for_migrations=True)
    try:
        cur, head = current_revision(engine), head_revision()
        return {"url": make_url(str(engine.url)).render_as_string(hide_password=True), "current": cur, "head": head,
                "up_to_date": cur == head}
    finally:
        engine.dispose()


def ensure_schema() -> None:
    from . import models  # noqa: F401
    from ..config import placeholder_settings
    if bad := [b for b in placeholder_settings() if b.startswith("CHATBOT_AI_DATABASE_URL")]:
        raise SchemaError(f"{bad[0].split('=')[0]} in backend/.env is still the example value; set a real URL or remove the line")
    if settings.db_auto_migrate:
        res = upgrade()
        if res["from"] != res["to"]:
            log.info("database migrated %s -> %s%s", res["from"] or "empty", res["to"],
                     f" (backup: {res['backup']})" if res["backup"] else "")
        return
    st = status()
    if not st["up_to_date"]:
        raise SchemaError(f"database schema is at {st['current'] or 'empty'} but the code needs {st['head']}. "
                          "Run `chatbot-ai db upgrade` (a backup is taken first).")
