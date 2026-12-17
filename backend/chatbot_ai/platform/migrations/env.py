"""Alembic environment. Run through chatbot_ai.platform.schema (or `chatbot-ai db ...`), which passes an open
connection inside one transaction; plain `alembic` from the backend folder works too (see alembic.ini)."""
from __future__ import annotations
from alembic import context
from chatbot_ai.platform import models  # noqa: F401  (registers every table on Base.metadata)
from chatbot_ai.platform.db import DATABASE_URL, Base, make_engine

config = context.config
target_metadata = Base.metadata


def _configure(**kw) -> None:
    context.configure(target_metadata=target_metadata, render_as_batch=True,   # SQLite needs batch mode for ALTERs
                      compare_type=True, compare_server_default=True, **kw)


if context.is_offline_mode():                       # `alembic upgrade head --sql`: emit SQL for review
    _configure(url=config.get_main_option("sqlalchemy.url") or DATABASE_URL, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    conn = config.attributes.get("connection")
    if conn is not None:                            # transaction owned by the caller (schema.upgrade)
        _configure(connection=conn)
        with context.begin_transaction():
            context.run_migrations()
    else:
        eng = make_engine(config.get_main_option("sqlalchemy.url") or DATABASE_URL, for_migrations=True)
        try:
            with eng.begin() as connection:
                _configure(connection=connection)
                with context.begin_transaction():
                    context.run_migrations()
        finally:
            eng.dispose()
