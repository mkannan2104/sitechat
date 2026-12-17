"""Alembic migrations: fresh install, model/migration agreement, downgrade round trip, adoption of databases
created before migrations existed (data kept), atomic rollback of a failing upgrade, concurrent starts,
and the concurrency-safe rate limiter. SQLite always; PostgreSQL when CHATBOT_AI_TEST_PG_URL is set."""
from __future__ import annotations
import sqlite3, threading
from datetime import datetime, timedelta
from pathlib import Path
import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from chatbot_ai.platform import db as pdb, schema, security
from chatbot_ai.platform.models import RateHit
from dbutil import BACKENDS, fresh_db

LEGACY_SQL = (Path(__file__).parent / "fixtures" / "legacy_platform_schema.sql").read_text()
RETRY_COLS = "attempts INTEGER NOT NULL DEFAULT 0, next_attempt_at DATETIME, text_body TEXT, html_body TEXT, "
NOW = datetime(2026, 12, 1, 12, 0, 0).isoformat(sep=" ")   # bound as text: valid on SQLite and PostgreSQL


@pytest.fixture(params=BACKENDS)
def url(request, tmp_path):
    with fresh_db(request.param, tmp_path) as u:
        yield u


def test_fresh_install_matches_models_and_round_trips(url):
    res = schema.upgrade(url, backup=False)
    assert res["from"] is None and res["to"] == schema.head_revision()
    assert schema.drift(url) == []                                   # migrations produce exactly the models
    eng = pdb.make_engine(url)
    try:
        insp = inspect(eng)
        assert schema.APP_TABLES <= set(insp.get_table_names())
        checks = {c["name"] for c in insp.get_check_constraints("chatbots")}
        assert {"ck_chatbots_build_status", "ck_chatbots_schedule_type", "ck_chatbots_max_pages_range"} <= checks
        assert {i["name"] for i in insp.get_indexes("crawl_executions")} == {
            "ix_crawl_executions_chatbot_created", "ix_crawl_executions_status_created"}
        assert {fk["name"] for fk in insp.get_foreign_keys("messages")} == {"fk_messages_conversation_id_conversations"}
    finally:
        eng.dispose()
    assert schema.upgrade(url, backup=False)["from"] == res["to"]    # idempotent
    schema.downgrade("base", url, backup=False)
    eng = pdb.make_engine(url)
    try:
        assert not (set(inspect(eng).get_table_names()) & schema.APP_TABLES)
    finally:
        eng.dispose()
    schema.upgrade(url, backup=False)
    assert schema.drift(url) == []


def test_check_constraints_and_cascades_enforced(url):
    schema.upgrade(url, backup=False)
    eng = pdb.make_engine(url)
    try:
        with eng.begin() as c:
            c.execute(text("INSERT INTO users (id, email, name, password_hash, notification_prefs, created_at) "
                           "VALUES (1, 'a@x.test', 'A', 'h', '{}', :t)"), {"t": NOW})
        bot = ("INSERT INTO chatbots (id, user_id, name, website_url, build_status, enabled, pages_indexed, chunks_indexed, "
               "schedule_type, schedule_cron, schedule_paused, max_pages, settings, widget, allowed_domains, conversion_rules, "
               "created_at, updated_at) VALUES (:id, 1, 'B', 'https://x.test', :bs, true, 0, 0, 'daily', '', false, :mp, "
               "'{}', '{}', '[]', '[]', :t, :t)")
        for bad in ({"bs": "weird", "mp": 50}, {"bs": "ready", "mp": 0}, {"bs": "ready", "mp": 501}):
            with pytest.raises(IntegrityError):
                with eng.begin() as c:
                    c.execute(text(bot), {"id": "cb_bad", "t": NOW, **bad})
        with eng.begin() as c:
            c.execute(text(bot), {"id": "cb_ok", "bs": "ready", "mp": 50, "t": NOW})
            c.execute(text("INSERT INTO conversations (id, chatbot_id, visitor_id, returning_visitor, is_preview, page_url, "
                           "user_agent, started_at, last_message_at, message_count, unanswered_count) "
                           "VALUES ('cv_1', 'cb_ok', 'v', false, false, '', '', :t, :t, 0, 0)"), {"t": NOW})
        with pytest.raises(IntegrityError):                              # role must be user|assistant
            with eng.begin() as c:
                c.execute(text("INSERT INTO messages (conversation_id, role, content, grounded, fallback, sources, latency_ms, "
                               "created_at) VALUES ('cv_1', 'system', 'x', false, false, '[]', 0, :t)"), {"t": NOW})
        with pytest.raises(IntegrityError):                              # foreign keys enforced
            with eng.begin() as c:
                c.execute(text(bot.replace(":id, 1,", ":id, 999,")), {"id": "cb_orphan", "bs": "ready", "mp": 5, "t": NOW})
        with eng.begin() as c:                                           # deleting a user removes its data
            c.execute(text("DELETE FROM users WHERE id = 1"))
            assert c.execute(text("SELECT count(*) FROM conversations")).scalar() == 0
    finally:
        eng.dispose()


def _legacy_db(path: Path, with_retry_columns: bool) -> str:
    """A database exactly as create_all() made it before migrations existed, with data in every relation."""
    sql = LEGACY_SQL if with_retry_columns else LEGACY_SQL.replace(RETRY_COLS, "")
    con = sqlite3.connect(path)
    con.executescript(sql)
    t = NOW
    con.executescript(f"""
        INSERT INTO users VALUES (1, 'old@x.test', 'Old', 'h', '{{}}', '{t}', '{t}');
        INSERT INTO chatbots VALUES ('cb_1', 1, 'Bot', 'https://x.test', 'ready', 1, NULL, NULL, 3, 9, '{t}', 'daily', '', 0,
                                     '{t}', 50, '{{}}', '{{}}', '[]', '[]', '{t}', '{t}');
        INSERT INTO pages (id, chatbot_id, page_id, url, title, summary, category, content_hash, status, render_method, words,
                           chunks, failures, first_seen_at) VALUES (1, 'cb_1', 'p1', 'https://x.test/a', 'A', '', '', 'h', 'active',
                           'http', 10, 1, 0, '{t}');
        INSERT INTO crawl_executions (id, chatbot_id, "trigger", status, stages, current_stage, created_at, pages_discovered,
                                      pages_crawled, pages_new, pages_updated, pages_unchanged, pages_removed, pages_failed, report)
               VALUES ('ex_1', 'cb_1', 'initial', 'completed', '[]', '', '{t}', 1, 1, 1, 0, 0, 0, 0, '{{}}');
        INSERT INTO conversations VALUES ('cv_1', 'cb_1', 'v1', 0, 0, '', '', '{t}', '{t}', 2, 0, NULL);
        INSERT INTO messages VALUES (1, 'cv_1', 'user', 'hi', 0, 0, '[]', 0, '{t}');
        INSERT INTO messages VALUES (2, 'cv_1', 'assistant', 'hello', 1, 0, '[]', 5, '{t}');
        INSERT INTO conversion_events VALUES (1, 'cb_1', 'cv_1', 'v1', 'lead', 'url_visit', '', '{t}');
        INSERT INTO rate_hits VALUES ('k', 1.0, 3);
    """)
    con.execute("INSERT INTO notifications (id, user_id, kind, dedupe_key, to_email, subject, status, created_at) "
                "VALUES (1, 1, 'welcome', 'welcome:1', 'old@x.test', 'Welcome', 'sent', ?)", (t,))
    con.commit(); con.close()
    return f"sqlite:///{path}"


COUNTS = {"users": 1, "chatbots": 1, "pages": 1, "crawl_executions": 1, "conversations": 1, "messages": 2,
          "conversion_events": 1, "notifications": 1, "rate_hits": 1}


@pytest.mark.parametrize("with_retry_columns,adopted", [(False, "0001_initial"), (True, "0002_notification_retry")])
def test_legacy_sqlite_database_is_adopted_with_data_intact(tmp_path, with_retry_columns, adopted):
    url = _legacy_db(tmp_path / "legacy.db", with_retry_columns)
    res = schema.upgrade(url)
    assert res["adopted"] == adopted and res["to"] == schema.head_revision()
    assert res["backup"] and Path(res["backup"]).exists()            # online backup taken before changing anything
    con = sqlite3.connect(res["backup"])
    assert con.execute("SELECT count(*) FROM messages").fetchone()[0] == 2
    con.close()
    assert schema.drift(url) == []                                   # now identical to a fresh install
    eng = pdb.make_engine(url)
    try:
        with eng.connect() as c:
            for table, n in COUNTS.items():
                assert c.execute(text(f"SELECT count(*) FROM {table}")).scalar() == n, table
            assert c.execute(text("SELECT attempts FROM notifications")).scalar() == 0
            assert c.execute(text("SELECT content FROM messages ORDER BY id")).scalars().all() == ["hi", "hello"]
            assert c.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
            assert c.exec_driver_sql("PRAGMA integrity_check").scalar() == "ok"
            names = {fk["name"] for fk in inspect(c).get_foreign_keys("conversion_events")}
            assert names == {"fk_conversion_events_chatbot_id_chatbots", "fk_conversion_events_conversation_id_conversations"}
        with eng.begin() as c:                                           # cascades still work after the table rebuilds
            c.execute(text("DELETE FROM users"))
            for table in ("chatbots", "pages", "conversations", "messages", "conversion_events", "notifications"):
                assert c.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0, table
    finally:
        eng.dispose()


def test_failing_upgrade_rolls_back_completely(tmp_path):
    url = _legacy_db(tmp_path / "legacy.db", with_retry_columns=True)
    con = sqlite3.connect(tmp_path / "legacy.db")
    con.execute("UPDATE chatbots SET build_status = 'bogus'"); con.commit(); con.close()   # violates the new CHECK
    with pytest.raises(Exception):
        schema.upgrade(url)
    eng = pdb.make_engine(url)
    try:
        assert schema.current_revision(eng) == "0002_notification_retry"          # stamped, nothing of 0003 applied
        with eng.connect() as c:
            assert c.execute(text("SELECT build_status FROM chatbots")).scalar() == "bogus"
            assert c.execute(text("SELECT count(*) FROM messages")).scalar() == 2
            assert not [t for t in inspect(c).get_table_names() if t.startswith("_alembic_tmp")]
            assert "ix_crawl_executions_status" in {i["name"] for i in inspect(c).get_indexes("crawl_executions")}
    finally:
        eng.dispose()
    con = sqlite3.connect(tmp_path / "legacy.db")
    con.execute("UPDATE chatbots SET build_status = 'ready'"); con.commit(); con.close()
    assert schema.upgrade(url)["to"] == schema.head_revision()                   # fixing the data lets it complete


def test_concurrent_starts_migrate_once(url):
    errors, results = [], []

    def run():
        try:
            results.append(schema.upgrade(url, backup=False))
        except Exception as e:                                           # pragma: no cover - reported below
            errors.append(e)
    threads = [threading.Thread(target=run) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert sum(1 for r in results if r["from"] != r["to"]) == 1          # exactly one process did the work
    assert schema.drift(url) == []


def test_rate_limiter_is_atomic_under_concurrency(url):
    schema.upgrade(url, backup=False)
    eng = pdb.make_engine(url)
    allowed, errors = [], []

    def worker():
        try:
            with Session(eng) as db:
                for _ in range(25):
                    allowed.append(security.hit(db, "burst", 60, 3600))
        except Exception as e:                                           # pragma: no cover
            errors.append(e)
    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    try:
        assert not errors
        with Session(eng) as db:
            assert db.get(RateHit, "burst").count == 200                    # no lost updates, no duplicate-key errors
        assert sum(allowed) == 60                                         # exactly the limit got through
        with Session(eng) as db:                                          # an expired window starts again at 1
            db.get(RateHit, "burst").window_start = 0.0; db.commit()
            assert security.hit(db, "burst", 60, 3600) is True
            db.expire_all(); assert db.get(RateHit, "burst").count == 1
    finally:
        eng.dispose()
