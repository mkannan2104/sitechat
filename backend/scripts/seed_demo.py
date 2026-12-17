"""Seed the demo data used for the README screenshots.

Everything this script creates is FICTIONAL TEST DATA:
  * "Brightwave Solar" is a made-up company: the local test website in backend/testsites/html-site.
  * "Alex Morgan" / alex@brightwave.test is a made-up person (.test is a reserved, never-deliverable domain).
  * The phone number (512-555-0199) and the brightwave.example address on the site are reserved fictional values.

What it does, through the real HTTP API so the normal build pipeline runs:
  1. creates (or updates) the verified demo account, with every optional email turned off
  2. creates a session for it and writes the token to run/demo_session.txt (used by take_screenshots.py)
  3. creates the "Brightwave Assistant" chatbot for http://127.0.0.1:5200/ and waits until it is ready
  4. sends a few sample visitor conversations through the public widget API (including off-topic questions
     the bot must refuse), so the conversations and analytics pages have content

Prerequisites (see "Reproducing the demo" in the root README):
  * the app is running with LOCAL email (Mailpit):  CHATBOT_AI_SMTP_USERNAME= ./start.sh
  * the Brightwave test site is running on :5200:     backend/scripts/testsites.sh start

Usage (from backend/):
  .venv/bin/python scripts/seed_demo.py            # create or update the demo data
  .venv/bin/python scripts/seed_demo.py --reset    # delete the demo account (and its chatbot) first, then seed again
  .venv/bin/python scripts/seed_demo.py --delete   # only delete the demo account
"""
from __future__ import annotations

import argparse
import secrets
import sys
import time
from datetime import timedelta

import httpx
from sqlalchemy import func, select

from chatbot_ai.config import settings
from chatbot_ai.platform.db import SessionLocal
from chatbot_ai.platform.models import AuthSession, Chatbot, Conversation, User, utcnow
from chatbot_ai.platform.security import hash_password, sha256

API = "http://127.0.0.1:8000"
SITE = "http://127.0.0.1:5200"
EMAIL = "alex@brightwave.test"
NAME = "Alex Morgan"
PASSWORD = "BrightwaveDemo2026"          # demo-only password for a local, fictional account
BOT_NAME = "Brightwave Assistant"
NO_EMAILS = {"chatbot_started": False, "chatbot_completed": False, "chatbot_failed": False, "crawl_completed": False,
             "crawl_failed": False, "account_alerts": False, "update_digest": "off"}
# (page the visitor is on, questions). Off-topic questions show the bot refusing to guess.
CONVERSATIONS = [
    ("/", ["How long is the panel warranty?", "Do you install home batteries?"]),
    ("/", ["Where are you based?", "What is the capital of France?"]),
    ("/products/", ["What panels do you sell?", "How much power does the Panel X400 produce?"]),
    ("/about/", ["Who founded Brightwave?", "How many installations have you done?"]),
    ("/blog/", ["Do you offer financing?"]),
    ("/contact.html", ["How can I contact you?", "Can you install in Dallas?"]),
]


def die(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def preflight() -> None:
    if settings.smtp_username:
        die("real SMTP is configured in backend/.env. Seed the demo with local email only, e.g.\n"
            "  ./stop.sh && CHATBOT_AI_SMTP_USERNAME= CHATBOT_AI_SMTP_PASSWORD= ./start.sh\n"
            "  CHATBOT_AI_SMTP_USERNAME= .venv/bin/python scripts/seed_demo.py")
    for url, what in ((f"{API}/health", "the API (run ./start.sh)"), (SITE, "the Brightwave test site (run scripts/testsites.sh start)")):
        try:
            httpx.get(url, timeout=5)
        except httpx.HTTPError:
            die(f"{what} is not reachable at {url}")


def new_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    with SessionLocal() as db:
        db.add(AuthSession(user_id=user_id, token_hash=sha256(token), expires_at=utcnow() + timedelta(days=7),
                           user_agent="seed_demo.py", ip="127.0.0.1"))
        db.commit()
    return token


def delete_demo() -> None:
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == EMAIL))
        if not u:
            print("no demo account to delete")
            return
        uid = u.id
        u.password_hash = hash_password(PASSWORD)
        db.commit()
    # the real endpoint: soft-deletes the chatbots (the worker purges vectors and files) and anonymises the account
    r = httpx.request("DELETE", f"{API}/api/me", json={"password": PASSWORD},
                      headers={"Authorization": f"Bearer {new_session(uid)}"}, timeout=30)
    r.raise_for_status()
    print("deleted the demo account and its chatbots")


def upsert_user() -> int:
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == EMAIL))
        if not u:
            u = User(email=EMAIL, name=NAME, email_verified_at=utcnow(), timezone="Asia/Kolkata", password_hash="")
            db.add(u)
        u.name, u.password_hash, u.notification_prefs = NAME, hash_password(PASSWORD), dict(NO_EMAILS)
        u.email_verified_at = u.email_verified_at or utcnow()
        db.commit()
        print(f"demo account: {EMAIL} / {PASSWORD}")
        return u.id


def ensure_chatbot(client: httpx.Client, user_id: int) -> str:
    with SessionLocal() as db:
        bot = db.scalar(select(Chatbot).where(Chatbot.user_id == user_id, Chatbot.name == BOT_NAME, Chatbot.deleted_at.is_(None)))
        bot_id = bot.id if bot else None
    if not bot_id:
        r = client.post("/api/chatbots", json={"website_url": f"{SITE}/", "name": BOT_NAME, "max_pages": 50, "schedule_type": "daily"})
        r.raise_for_status()
        bot_id = r.json()["id"]
        print(f"created chatbot {bot_id}, building (crawl -> LLM processing -> indexing)...")
    t0 = time.time()
    while True:
        b = client.get(f"/api/chatbots/{bot_id}").json()
        if b["build_status"] == "ready":
            print(f"chatbot {bot_id} is ready ({time.time() - t0:.0f}s)")
            return bot_id
        if b["build_status"] == "failed":
            die(f"the chatbot build failed: see the Update history tab for {bot_id}")
        if time.time() - t0 > 900:
            die("the build did not finish within 15 minutes")
        time.sleep(5)


def seed_conversations(bot_id: str) -> None:
    with SessionLocal() as db:
        n = db.scalar(select(func.count(Conversation.id)).where(Conversation.chatbot_id == bot_id, Conversation.is_preview.is_(False)))
    if n:
        print(f"{n} visitor conversations already exist; skipping (use --reset to start over)")
        return
    with httpx.Client(base_url=API, headers={"Origin": SITE}, timeout=180) as w:
        for page, questions in CONVERSATIONS:
            visitor, conv = f"demo-{secrets.token_hex(6)}", None
            for q in questions:
                r = w.post(f"/widget/{bot_id}/chat", json={"visitor_id": visitor, "message": q, "conversation_id": conv,
                                                            "page_url": SITE + page, "stream": False})
                r.raise_for_status()
                d = r.json()
                conv = d["conversation_id"]
                print(f"  Q: {q}\n  A: {d['answer'][:110]}{' (refused: not on the website)' if d['fallback'] else ''}")
    print(f"seeded {len(CONVERSATIONS)} visitor conversations")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reset", action="store_true", help="delete the demo account first, then seed again")
    ap.add_argument("--delete", action="store_true", help="only delete the demo account")
    a = ap.parse_args()
    preflight()
    if a.reset or a.delete:
        delete_demo()
        if a.delete:
            return
    uid = upsert_user()
    token = new_session(uid)
    (settings.run_dir / "demo_session.txt").write_text(token)
    with httpx.Client(base_url=API, headers={"Authorization": f"Bearer {token}"}, timeout=60) as client:
        bot_id = ensure_chatbot(client, uid)
    (settings.run_dir / "demo_chatbot.txt").write_text(bot_id)
    seed_conversations(bot_id)
    print(f"\ndone. Sign in at http://127.0.0.1:3000/login as {EMAIL} / {PASSWORD}\n"
          "(the sign-in code arrives in the local inbox at http://127.0.0.1:8025),\n"
          "or run: .venv/bin/python scripts/take_screenshots.py")


if __name__ == "__main__":
    main()
