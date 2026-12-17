"""Test databases: a fresh SQLite file, or a fresh PostgreSQL database when CHATBOT_AI_TEST_PG_URL is set
(e.g. postgresql+psycopg://postgres:pw@127.0.0.1:55432/postgres). PostgreSQL cases are skipped otherwise."""
from __future__ import annotations
import os, secrets
from contextlib import contextmanager
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

PG_URL = os.environ.get("CHATBOT_AI_TEST_PG_URL", "")
BACKENDS = ["sqlite", pytest.param("postgres", marks=pytest.mark.skipif(not PG_URL, reason="CHATBOT_AI_TEST_PG_URL not set"))]


@contextmanager
def fresh_db(backend: str, tmp_path):
    if backend == "sqlite":
        yield f"sqlite:///{tmp_path / 'test.db'}"
        return
    name = f"cbtest_{secrets.token_hex(4)}"
    admin = create_engine(PG_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        yield make_url(PG_URL).set(database=name).render_as_string(hide_password=False)
    finally:
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()
