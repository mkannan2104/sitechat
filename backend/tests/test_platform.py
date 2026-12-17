"""SaaS platform API: accounts + OTP, ownership isolation, lifecycle, schedule, widget chat, conversions, analytics,
notification de-duplication, scheduler. Hermetic: a fresh database built by the migrations (SQLite, plus PostgreSQL
when CHATBOT_AI_TEST_PG_URL is set), captured SMTP, fake RAG engine (no LLM needed)."""
from __future__ import annotations
import json, re
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from chatbot_ai.api.app import app
from chatbot_ai.platform import db as pdb, email as pemail, schema, widget_api, worker
from dbutil import BACKENDS, fresh_db
from chatbot_ai.platform.email_templates import sample_contexts
from chatbot_ai.platform.models import Chatbot, CrawlExecution, Notification


@pytest.fixture(params=BACKENDS)
def env(request, tmp_path, monkeypatch):
    ctx = fresh_db(request.param, tmp_path)
    url = ctx.__enter__()
    request.addfinalizer(lambda: ctx.__exit__(None, None, None))
    schema.upgrade(url, backup=False)                    # the schema comes from the migrations, as in production
    eng = pdb.make_engine(url)
    request.addfinalizer(eng.dispose)
    pdb.SessionLocal.configure(bind=eng)
    outbox = []
    monkeypatch.setattr(pemail, "send_raw", lambda to, subject, text, html, headers=None: outbox.append(
        {"to": to, "subject": subject, "text": text, "html": html, "headers": headers or {}}))
    monkeypatch.setattr("chatbot_ai.platform.chatbots_api.sync_chatbot_config", lambda bot: None)

    class FakeEngine:
        in_flight = 0
        async def chat(self, tenant, chatbot, q, hist):
            from chatbot_ai.rag.engine import ChatResult
            return ChatResult("We open at 8.", [{"url": "https://x.test/hours", "title": "Hours", "score": 0.8}], True, False)
        async def chat_stream(self, tenant, chatbot, q, hist):
            if "unknown" in q:
                yield {"type": "token", "text": "Sorry"}
                yield {"type": "done", "answer": "Sorry, I don't know.", "fallback": True, "grounded": False, "sources": []}
            else:
                yield {"type": "token", "text": "We open "}; yield {"type": "token", "text": "at 8."}
                yield {"type": "done", "answer": "We open at 8.", "fallback": False, "grounded": True,
                       "sources": [{"url": "https://x.test/hours", "title": "Hours", "score": 0.8}], "history_len": len(hist)}
    monkeypatch.setitem(widget_api.runtime, "engine", FakeEngine())
    yield TestClient(app), outbox
    pdb.SessionLocal.configure(bind=pdb.engine)


def otp(outbox, to):
    """The latest one-time code emailed to `to` (codes are in the body only, never in the subject)."""
    for m in reversed(outbox):
        mm = re.search(r"^    (\d{6})$", m["text"], re.M)
        if m["to"] == to and mm:
            assert mm.group(1) not in m["subject"]
            return mm.group(1)


def login(c, outbox, email, password="Passw0rd!"):
    """Both sign-in steps: password, then the emailed code. Returns the session token."""
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200 and r.json()["otp_required"] and "token" not in r.json()
    r = c.post("/api/auth/login/verify", json={"email": email, "code": otp(outbox, email)})
    assert r.status_code == 200
    return r.json()["token"]


def signup(c, outbox, email, name="Tester"):
    assert c.post("/api/auth/register", json={"name": name, "email": email, "password": "Passw0rd!"}).status_code == 201
    r = c.post("/api/auth/verify-email", json={"email": email, "code": otp(outbox, email)})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def ready_bot(c, h, url="https://lumen.test/"):
    b = c.post("/api/chatbots", headers=h, json={"website_url": url, "name": "Lumen"}).json()
    with pdb.SessionLocal() as s:
        bot = s.get(Chatbot, b["id"]); bot.build_status = "ready"
        s.query(CrawlExecution).filter_by(chatbot_id=bot.id).update({"status": "completed"}); s.commit()
    return b["id"]


def chat(c, bid, vid, msg, conv=None, origin=None):
    hdr = {"Origin": origin} if origin else {}
    with c.stream("POST", f"/widget/{bid}/chat", headers=hdr, json={"visitor_id": vid, "message": msg, "conversation_id": conv}) as r:
        if r.status_code != 200:
            return r.status_code, None, ""
        evs = [json.loads(l[6:]) for l in r.iter_lines() if l.startswith("data: ")]
    conv = next(e["conversation_id"] for e in evs if e["type"] == "meta")
    return 200, conv, "".join(e.get("text", "") for e in evs if e["type"] == "token")


def test_register_verify_login_and_otp_rules(env):
    c, outbox = env
    r = c.post("/api/auth/register", json={"name": "A", "email": "not-an-email", "password": "Passw0rd!"})
    assert r.status_code == 422 and "valid email" in r.json()["detail"]
    assert c.post("/api/auth/register", json={"name": "A", "email": "a@x.test", "password": "short"}).status_code == 422
    assert c.post("/api/auth/register", json={"name": "A", "email": "a@x.test", "password": "Passw0rd!"}).status_code == 201
    assert c.post("/api/auth/resend-otp", json={"email": "a@x.test"}).status_code == 429          # cooldown
    assert c.post("/api/auth/login", json={"email": "a@x.test", "password": "Passw0rd!"}).status_code == 403   # unverified
    code = otp(outbox, "a@x.test")
    for i in range(5):
        r = c.post("/api/auth/verify-email", json={"email": "a@x.test", "code": f"{(int(code) + 1 + i) % 10**6:06d}"})
        assert r.status_code == 400
    assert "Too many" in c.post("/api/auth/verify-email", json={"email": "a@x.test", "code": code}).json()["detail"]   # locked
    with pdb.SessionLocal() as s:                       # expire cooldown, request a fresh code
        from chatbot_ai.platform.models import OtpCode
        for o in s.scalars(select(OtpCode)): o.created_at -= timedelta(minutes=5)
        s.commit()
    assert c.post("/api/auth/resend-otp", json={"email": "a@x.test"}).status_code == 200
    tok = c.post("/api/auth/verify-email", json={"email": "a@x.test", "code": otp(outbox, "a@x.test")}).json()["token"]
    assert c.get("/api/me", headers={"Authorization": f"Bearer {tok}"}).json()["email_verified"] is True
    assert c.post("/api/auth/login", json={"email": "a@x.test", "password": "wrong1234"}).status_code == 401
    t2 = login(c, outbox, "a@x.test")
    assert c.post("/api/auth/logout", headers={"Authorization": f"Bearer {t2}"}).status_code == 200
    assert c.get("/api/me", headers={"Authorization": f"Bearer {t2}"}).status_code == 401
    assert any(m["subject"].startswith("Welcome") for m in outbox)


def test_password_reset_revokes_sessions_and_no_enumeration(env):
    c, outbox = env
    h = signup(c, outbox, "r@x.test")
    assert c.post("/api/auth/forgot-password", json={"email": "nobody@x.test"}).status_code == 200   # same answer, no email
    assert not [m for m in outbox if m["to"] == "nobody@x.test"]
    assert c.post("/api/auth/forgot-password", json={"email": "r@x.test"}).status_code == 200
    code = otp(outbox, "r@x.test")
    assert c.post("/api/auth/reset-password", json={"email": "r@x.test", "code": code, "password": "Newpass123"}).status_code == 200
    assert c.get("/api/me", headers=h).status_code == 401                                         # old session revoked
    assert login(c, outbox, "r@x.test", "Newpass123")


def test_chatbot_ownership_isolation_and_lifecycle(env):
    c, outbox = env
    ha, hb = signup(c, outbox, "owner@x.test"), signup(c, outbox, "other@x.test")
    r = c.post("/api/chatbots", headers=ha, json={"website_url": "lumen.test", "name": "Lumen"})
    assert r.status_code == 201 and r.json()["website_url"] == "https://lumen.test" and r.json()["status"] == "processing"
    bid = r.json()["id"]
    assert any("was created" in m["subject"] for m in outbox if m["to"] == "owner@x.test")         # chatbot-created email
    for path in (f"/api/chatbots/{bid}", f"/api/chatbots/{bid}/pages", f"/api/chatbots/{bid}/executions", f"/api/chatbots/{bid}/analytics"):
        assert c.get(path, headers=hb).status_code == 404                                           # other user can't see it
    assert c.delete(f"/api/chatbots/{bid}", headers=hb).status_code == 404
    assert c.get("/api/chatbots", headers=hb).json()["total"] == 0
    assert c.post(f"/api/chatbots/{bid}/crawl", headers=ha).status_code == 409                     # initial build already queued
    with pdb.SessionLocal() as s:
        s.get(Chatbot, bid).build_status = "ready"; s.query(CrawlExecution).update({"status": "completed"}); s.commit()
    assert c.post(f"/api/chatbots/{bid}/crawl", headers=ha).json()["trigger"] == "manual"
    for a, st in (("deactivate", "inactive"), ("activate", "active"), ("archive", "archived"), ("restore", "active")):
        assert c.post(f"/api/chatbots/{bid}/actions/{a}", headers=ha).json()["status"] == st
    lst = c.get("/api/chatbots?status=active&q=lumen&sort=name&order=asc", headers=ha).json()
    assert lst["total"] == 1 and lst["counts"]["all"] == 1
    p = c.patch(f"/api/chatbots/{bid}", headers=ha, json={"widget": {"color": "#123456"}, "allowed_domains": ["https://Shop.test/x", "*.lumen.test"],
                                                            "conversion_rules": [{"type": "url_visit", "name": "Booked", "value": "/thanks"}]}).json()
    assert p["widget"]["color"] == "#123456" and p["allowed_domains"] == ["*.lumen.test", "shop.test"]
    assert c.patch(f"/api/chatbots/{bid}", headers=ha, json={"widget": {"color": "red"}}).status_code == 422
    assert c.delete(f"/api/chatbots/{bid}", headers=ha).status_code == 200
    assert c.get(f"/api/chatbots/{bid}", headers=ha).status_code == 404
    with pdb.SessionLocal() as s:                                                                  # running/queued crawls cancelled
        assert {e.status for e in s.scalars(select(CrawlExecution).where(CrawlExecution.chatbot_id == bid))} <= {"completed", "cancelled"}


def test_schedule_validation_and_scheduler_tick(env):
    c, outbox = env
    h = signup(c, outbox, "s@x.test")
    bid = ready_bot(c, h)
    assert "every 15 minutes" in c.put(f"/api/chatbots/{bid}/schedule", headers=h, json={"type": "custom", "cron": "*/5 * * * *"}).json()["detail"]
    assert c.put(f"/api/chatbots/{bid}/schedule", headers=h, json={"type": "custom", "cron": "nope"}).status_code == 422
    s = c.put(f"/api/chatbots/{bid}/schedule", headers=h, json={"type": "custom", "cron": "0 */6 * * *"}).json()
    assert len(s["upcoming"]) == 5
    assert c.post(f"/api/chatbots/{bid}/schedule/pause", headers=h).json()["next_crawl_at"] is None
    c.post(f"/api/chatbots/{bid}/schedule/resume", headers=h)
    with pdb.SessionLocal() as ss:
        ss.get(Chatbot, bid).next_crawl_at = pdb.utcnow() - timedelta(minutes=1); ss.commit()
    assert worker.scheduler_tick() == 1
    assert worker.scheduler_tick() == 0                       # next run advanced, and no duplicate while queued
    ex = c.get(f"/api/chatbots/{bid}/executions", headers=h).json()["items"][0]
    assert ex["trigger"] == "scheduled" and ex["status"] == "queued"
    assert worker.claim_next() == ex["id"] and worker.claim_next() is None      # atomic claim


def test_widget_chat_conversions_analytics(env):
    c, outbox = env
    h = signup(c, outbox, "w@x.test")
    bid = ready_bot(c, h)
    c.patch(f"/api/chatbots/{bid}", headers=h, json={"conversion_rules": [{"type": "url_visit", "name": "Booked", "value": "/thank-you"},
                                                                          {"type": "custom_event", "name": "Signup", "value": "signup"}]})
    cfg = c.get(f"/widget/{bid}/config").json()
    assert cfg["available"] and cfg["track_page_views"]
    st, conv, text = chat(c, bid, "visitor_00000001", "When do you open?")
    assert st == 200 and text == "We open at 8."
    st, conv2, _ = chat(c, bid, "visitor_00000001", "I asked something unknown", conv)
    assert conv2 == conv                                       # same conversation continues server-side
    assert chat(c, bid, "visitor_00000001", "again", conv="cv_doesnotexist")[1] != conv   # unknown id -> new conversation
    assert chat(c, bid, "x", "hi")[0] == 422
    assert c.post(f"/widget/{bid}/events", json={"visitor_id": "visitor_00000001", "type": "page_view", "page_url": "https://lumen.test/thank-you", "conversation_id": conv}).json()["converted"]
    assert c.post(f"/widget/{bid}/events", json={"visitor_id": "visitor_00000001", "type": "page_view", "page_url": "https://lumen.test/thank-you", "conversation_id": conv}).json()["recorded"] == []
    assert not c.post(f"/widget/{bid}/events", json={"visitor_id": "visitor_99999999", "type": "custom_event", "name": "signup"}).json()["converted"]  # never chatted
    c.post(f"/api/chatbots/{bid}/preview-chat", headers=h, json={"message": "owner test", "stream": False})
    a = c.get(f"/api/chatbots/{bid}/analytics", headers=h).json()
    t = a["totals"]
    assert t["conversations"] == 2 and t["unique_visitors"] == 1 and t["returning_visitors"] == 1    # preview excluded
    assert t["conversions"] == 1 and t["conversion_rate"] == 50.0 and t["unanswered_messages"] == 1
    assert a["unanswered_questions"][0]["question"] == "I asked something unknown"
    assert sum(p["conversations"] for p in a["series"]) == 2
    conv_list = c.get(f"/api/conversations?chatbot_id={bid}&outcome=converted", headers=h).json()
    assert conv_list["total"] == 1
    d = c.get(f"/api/conversations/{conv}", headers=h).json()
    assert [m["role"] for m in d["messages"]] == ["user", "assistant", "user", "assistant"] and d["conversions"][0]["name"] == "Booked"
    assert c.get("/api/conversations?include_preview=true", headers=h).json()["total"] == 3
    dash = c.get("/api/dashboard?granularity=week", headers=h).json()
    assert dash["stats"]["total_conversations"] == 2 and dash["performance"][0]["conversions"] == 1
    # allowed domains + availability
    c.patch(f"/api/chatbots/{bid}", headers=h, json={"allowed_domains": ["*.lumen.test"]})
    assert c.get(f"/widget/{bid}/config", headers={"Origin": "https://evil.test"}).status_code == 403
    assert c.get(f"/widget/{bid}/config", headers={"Origin": "https://www.lumen.test"}).status_code == 200
    assert chat(c, bid, "visitor_00000002", "hi", origin="https://evil.test")[0] == 403
    c.post(f"/api/chatbots/{bid}/actions/deactivate", headers=h)
    assert chat(c, bid, "visitor_00000002", "hi", origin="https://lumen.test")[0] == 503
    assert c.get("/widget/cb_0000000000000000/config").status_code == 404


def test_notification_dedupe_and_prefs(env):
    c, outbox = env
    h = signup(c, outbox, "n@x.test")
    with pdb.SessionLocal() as s:
        from chatbot_ai.platform.models import User
        u = s.scalar(select(User).where(User.email == "n@x.test"))
        samples = sample_contexts()
        kw = dict(kind="update_failed", dedupe_key="crawl_failed:ex_1", user=u, ctx=samples["update_failed"])
        assert pemail.notify(s, **kw) == "sent" and pemail.notify(s, **kw) == "duplicate"
        assert pemail.notify(s, kind="update_completed", dedupe_key="cc:1", user=u,
                             ctx=samples["update_completed"]) == "skipped"                          # off by default
    assert c.put("/api/me/notifications", headers=h, json={"prefs": {"crawl_completed": True}}).json()["notification_prefs"]["crawl_completed"]
    assert c.put("/api/me/notifications", headers=h, json={"prefs": {"bogus": True}}).status_code == 422
    with pdb.SessionLocal() as s:
        assert s.query(Notification).filter_by(dedupe_key="crawl_failed:ex_1").count() == 1


def test_email_failures_retry_and_otp_errors(env, monkeypatch):
    import smtplib
    c, outbox = env
    monkeypatch.setattr(pemail.time, "sleep", lambda s: None)
    down = {"on": True}
    real = pemail.send_raw

    def flaky(to, subject, text, html, headers=None):
        if down["on"]:
            raise ConnectionRefusedError("smtp unreachable")
        real(to, subject, text, html, headers)
    monkeypatch.setattr(pemail, "send_raw", flaky)

    # a one-time code that cannot be sent is reported to the user at once (never a silent "check your inbox")
    r = c.post("/api/auth/register", json={"name": "Mail", "email": "m@x.test", "password": "Passw0rd!"})
    assert r.status_code == 502 and "could not send" in r.json()["detail"]
    with pdb.SessionLocal() as s:
        n = s.scalar(select(Notification).where(Notification.kind == "verify_email"))
        assert n.status == "failed" and n.next_attempt_at is None and n.html_body is None    # OTPs are not queued
    down["on"] = False                                                         # retry straight away: no cooldown after a failed send
    assert c.post("/api/auth/resend-otp", json={"email": "m@x.test"}).status_code == 200 and otp(outbox, "m@x.test")
    down["on"] = True

    # an alert that fails is kept and delivered by the worker once SMTP is back
    with pdb.SessionLocal() as s:
        from chatbot_ai.platform.models import User
        u = s.scalar(select(User).where(User.email == "m@x.test"))
        assert pemail.notify(s, kind="update_failed", dedupe_key="cf:1", user=u,
                             ctx=sample_contexts()["update_failed"]) == "failed"
        n = s.scalar(select(Notification).where(Notification.dedupe_key == "cf:1"))
        assert n.html_body and n.next_attempt_at and n.attempts == 1
        n.next_attempt_at = pdb.utcnow() - timedelta(seconds=1); s.commit()
    assert pemail.retry_failed() == {"sent": 0, "failed": 1}                      # still down: rescheduled, not dropped
    with pdb.SessionLocal() as s:
        n = s.scalar(select(Notification).where(Notification.dedupe_key == "cf:1"))
        assert n.status == "failed" and n.attempts == 2 and n.next_attempt_at > pdb.utcnow()
        n.next_attempt_at = pdb.utcnow() - timedelta(seconds=1); s.commit()
    down["on"] = False
    assert pemail.retry_failed() == {"sent": 1, "failed": 0}
    with pdb.SessionLocal() as s:
        n = s.scalar(select(Notification).where(Notification.dedupe_key == "cf:1"))
        assert n.status == "sent" and n.html_body is None and n.next_attempt_at is None
    assert outbox[-1]["subject"] == "Update didn't finish: “Acme Help”"
    assert outbox[-1]["headers"]["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"    # headers rebuilt on retry

    # transient vs permanent classification
    assert pemail._transient(smtplib.SMTPResponseException(451, b"greylisted"))
    assert not pemail._transient(smtplib.SMTPAuthenticationError(535, b"bad credentials"))
    assert not pemail._transient(smtplib.SMTPRecipientsRefused({"a@b": (550, b"no such user")}))


def test_otp_attempt_limit_holds_under_parallel_guesses(env):
    import threading
    from chatbot_ai.config import settings
    from chatbot_ai.platform.models import OtpCode
    c, outbox = env
    assert c.post("/api/auth/register", json={"name": "P", "email": "p@x.test", "password": "Passw0rd!"}).status_code == 201
    code = otp(outbox, "p@x.test")
    wrong = "000000" if code != "000000" else "111111"
    replies = []
    def guess():
        replies.append(c.post("/api/auth/verify-email", json={"email": "p@x.test", "code": wrong}).json()["detail"])
    threads = [threading.Thread(target=guess) for _ in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(replies) == 12 and 1 <= sum("isn't right" in r for r in replies) <= settings.otp_max_attempts - 1
    with pdb.SessionLocal() as s:
        assert s.scalar(select(OtpCode.attempts).where(OtpCode.purpose == "verify_email")) == settings.otp_max_attempts
    r = c.post("/api/auth/verify-email", json={"email": "p@x.test", "code": code})     # even the right code is now refused
    assert r.status_code == 400 and "Too many" in r.json()["detail"]


def test_friendly_custom_schedule_in_owner_time_zone(env):
    from datetime import datetime
    c, outbox = env
    h = signup(c, outbox, "tz@x.test")
    bid = ready_bot(c, h)
    url = f"/api/chatbots/{bid}/schedule"
    assert c.put(url, headers=h, json={"type": "custom", "days": [], "time": "09:00", "timezone": "Asia/Kolkata"}).json()["detail"] == "Choose at least one day."
    assert c.put(url, headers=h, json={"type": "custom", "days": [1], "time": "25:00", "timezone": "Asia/Kolkata"}).json()["detail"].startswith("Choose a time")
    assert c.put(url, headers=h, json={"type": "daily", "timezone": "Mars/Base"}).json()["detail"] == "We don't recognise this time zone."
    s = c.put(url, headers=h, json={"type": "custom", "days": [4, 1], "time": "09:00", "timezone": "Asia/Kolkata"}).json()
    assert s["days"] == [1, 4] and s["time"] == "09:00" and s["timezone"] == "Asia/Kolkata"
    assert s["summary"] == "Mondays and Thursdays at 09:00"
    for u in s["upcoming"]:                                    # every run is 09:00 India time = 03:30 UTC on Mon/Thu
        t = datetime.fromisoformat(u.rstrip("Z"))
        assert (t.hour, t.minute) == (3, 30) and t.isoweekday() in (1, 4)
    assert c.get(f"/api/chatbots/{bid}", headers=h).json()["schedule"]["summary"] == "Mondays and Thursdays at 09:00"
    assert c.put(url, headers=h, json={"type": "weekly"}).json()["summary"] == "Every week"


# ---------------------------------------------------------------------------------------------- email system
def test_every_email_template_renders_completely():
    from datetime import datetime
    from chatbot_ai.config import settings
    from chatbot_ai.platform.email_templates import TEMPLATES, TemplateError, render, render_fallback
    samples = sample_contexts()
    assert set(samples) == set(TEMPLATES)
    year = str(datetime.now().year)
    for kind, t in TEMPLATES.items():
        unsub = "https://app.test/unsubscribe?token=t" if t.category else None
        em = render(kind, {**samples[kind], "tz": "Asia/Kolkata"}, name="Alex Morgan", unsubscribe_url=unsub)
        assert em.subject and em.preheader and em.heading, kind
        for part in (em.html, em.text):
            assert settings.brand_name in part and f"© {year}" in part and "/privacy" in part and "/terms" in part, kind
            assert settings.contact_email in part, kind                                  # support contact
            assert "None" not in part and "{" not in part.split("<body", 1)[-1], kind     # no unfilled values
        assert ("Hi Alex," in em.text) == t.greet, kind                                  # personal greeting
        assert em.html.startswith("<!DOCTYPE html>") and "<!--[if mso]>" in em.html and "max-width:600px" in em.html
        assert ("Unsubscribe" in em.text) == bool(t.category), kind                      # never on security emails
        if t.security:
            assert "security email" in em.text and "Wasn't you?" in em.text or "Didn't ask" in em.text or "Keep this code" in em.text, kind
        if kind in ("verify_email", "login_code", "password_reset"):
            assert "482913" in em.text and "482913" not in em.subject and "10 minutes" in em.text and "IST" in em.text
    # times are shown in the reader's time zone
    assert "IST" in render("update_completed", {**samples["update_completed"], "tz": "Asia/Kolkata"}).text
    # values are escaped, never interpreted as HTML
    em = render("chatbot_created", {**samples["chatbot_created"], "bot_name": "<script>x</script>"})
    assert "<script>x" not in em.html and "&lt;script&gt;x" in em.html
    # validation: missing values are refused; notifications fall back to a generic email, codes never do
    with pytest.raises(TemplateError):
        render("chatbot_failed", {"chatbot_id": "cb_1", "bot_name": "X"})
    with pytest.raises(TemplateError):
        render("nope", {})
    fb = render_fallback("chatbot_failed", name="Alex")
    assert "There's an update on your account" in fb.text and "Hi Alex," in fb.text


def test_notify_falls_back_or_refuses_on_incomplete_values(env):
    from chatbot_ai.platform.email_templates import TemplateError
    from chatbot_ai.platform.models import User
    c, outbox = env
    signup(c, outbox, "fb@x.test")
    with pdb.SessionLocal() as s:
        u = s.scalar(select(User).where(User.email == "fb@x.test"))
        assert pemail.notify(s, kind="chatbot_failed", dedupe_key="fb:1", user=u, ctx={"bot_name": "X"}) == "sent"
        assert outbox[-1]["subject"].startswith("An update from")
        with pytest.raises(TemplateError):
            pemail.notify(s, kind="login_code", dedupe_key="fb:2", user=u, ctx={})


def test_sign_in_needs_the_emailed_code(env):
    c, outbox = env
    signup(c, outbox, "li@x.test")
    r = c.post("/api/auth/login", json={"email": "li@x.test", "password": "Passw0rd!"},
               headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/120.0 Safari/537.36"})
    body = r.json()
    assert r.status_code == 200 and body == {"otp_required": True, "email": "li@x.test", "expires_in": 600, "resend_after": 60}
    mail = outbox[-1]
    assert mail["subject"] == "Your SiteChat sign-in code" and "Chrome on macOS" in mail["text"] and "Wasn't you?" in mail["text"]
    code = otp(outbox, "li@x.test")
    wrong = "000000" if code != "000000" else "111111"
    assert "isn't right" in c.post("/api/auth/login/verify", json={"email": "li@x.test", "code": wrong}).json()["detail"]
    r = c.post("/api/auth/login/verify", json={"email": "li@x.test", "code": code})
    assert r.status_code == 200 and r.json()["token"] and r.json()["user"]["email"] == "li@x.test"
    assert c.post("/api/auth/login/verify", json={"email": "li@x.test", "code": code}).status_code == 400   # used once
    # a second submit within the cooldown doesn't send another email, the code already sent still works
    with pdb.SessionLocal() as s:
        from chatbot_ai.platform.models import OtpCode
        for o in s.scalars(select(OtpCode)): o.created_at -= timedelta(minutes=2)
        s.commit()
    n = len(outbox)
    c.post("/api/auth/login", json={"email": "li@x.test", "password": "Passw0rd!"})
    r = c.post("/api/auth/login", json={"email": "li@x.test", "password": "Passw0rd!"})
    assert r.status_code == 200 and r.json()["otp_required"] and len(outbox) == n + 1
    assert c.post("/api/auth/login/resend", json={"email": "li@x.test"}).status_code == 429           # cooldown
    with pdb.SessionLocal() as s:
        from chatbot_ai.platform.models import OtpCode
        for o in s.scalars(select(OtpCode)): o.created_at -= timedelta(minutes=2)
        s.commit()
    assert c.post("/api/auth/login/resend", json={"email": "li@x.test"}).status_code == 200 and len(outbox) == n + 2
    assert c.post("/api/auth/login/verify", json={"email": "li@x.test", "code": otp(outbox, "li@x.test")}).status_code == 200
    # resend without a password step first: same answer, but nothing is sent
    n = len(outbox)
    assert c.post("/api/auth/login/resend", json={"email": "li@x.test"}).json()["sent"] is True and len(outbox) == n
    assert c.post("/api/auth/login/resend", json={"email": "ghost@x.test"}).status_code == 200 and len(outbox) == n


def test_time_zone_summary_setting_and_validation(env):
    c, outbox = env
    assert c.post("/api/auth/register", json={"name": "Tia", "email": "tz2@x.test", "password": "Passw0rd!",
                                              "timezone": "Asia/Kolkata"}).status_code == 201
    tok = c.post("/api/auth/verify-email", json={"email": "tz2@x.test", "code": otp(outbox, "tz2@x.test")}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    me = c.get("/api/me", headers=h).json()
    assert me["timezone"] == "Asia/Kolkata" and me["notification_prefs"]["update_digest"] == "weekly"
    assert "IST" in next(m for m in outbox if m["to"] == "tz2@x.test" and "verification" in m["subject"])["text"]
    assert c.patch("/api/me", headers=h, json={"timezone": "Mars/Base"}).status_code == 422
    assert c.patch("/api/me", headers=h, json={"timezone": "Europe/London"}).json()["timezone"] == "Europe/London"
    assert c.patch("/api/me", headers=h, json={"name": "Tia R"}).json()["name"] == "Tia R"
    assert c.put("/api/me/notifications", headers=h, json={"prefs": {"update_digest": "daily"}}).json()["notification_prefs"]["update_digest"] == "daily"
    assert c.put("/api/me/notifications", headers=h, json={"prefs": {"update_digest": "hourly"}}).status_code == 422
    assert c.put("/api/me/notifications", headers=h, json={"prefs": {"crawl_failed": "yes"}}).status_code == 422


def test_unsubscribe_links_and_email_history(env, monkeypatch):
    from chatbot_ai.platform.models import User
    c, outbox = env
    h = signup(c, outbox, "un@x.test")
    with pdb.SessionLocal() as s:
        u = s.scalar(select(User).where(User.email == "un@x.test"))
        assert pemail.notify(s, kind="update_failed", dedupe_key="u:1", user=u, ctx=sample_contexts()["update_failed"]) == "sent"
    mail = outbox[-1]
    token = re.search(r"/unsubscribe\?token=([\w.\-]+)", mail["text"]).group(1)
    assert mail["headers"]["List-Unsubscribe"] == f"<http://127.0.0.1:3000/api/email/unsubscribe?token={token}>" or \
        mail["headers"]["List-Unsubscribe"].endswith(f"/api/email/unsubscribe?token={token}>")
    info = c.get(f"/api/email/unsubscribe?token={token}").json()
    assert info == {"email_masked": "un•@x.test", "category": "crawl_failed", "label": "update problem", "subscribed": True}
    assert c.post(f"/api/email/unsubscribe?token={token}").json() == {"ok": True, "label": "update problem"}
    assert c.get("/api/me", headers=h).json()["notification_prefs"]["crawl_failed"] is False
    assert c.get(f"/api/email/unsubscribe?token={token}").json()["subscribed"] is False
    with pdb.SessionLocal() as s:
        u = s.get(User, u.id)
        assert pemail.notify(s, kind="update_failed", dedupe_key="u:2", user=u, ctx=sample_contexts()["update_failed"]) == "skipped"
    for bad in (token[:-2] + "xx", token.replace("crawl_failed", "chatbot_failed"), "1.update_digest", "junk"):
        assert c.get(f"/api/email/unsubscribe?token={bad}").status_code == 400
    # security emails never carry unsubscribe links
    assert not any("List-Unsubscribe" in m["headers"] for m in outbox if "verification" in m["subject"] or "Welcome" in m["subject"])
    # history: newest first, plain labels and notes, nobody else's emails
    signup(c, outbox, "other2@x.test")
    with pdb.SessionLocal() as s:
        u = s.get(User, u.id)
        monkeypatch.setattr(pemail, "send_raw", lambda *a, **k: (_ for _ in ()).throw(ConnectionRefusedError("down")))
        monkeypatch.setattr(pemail.time, "sleep", lambda s: None)
        pemail.notify(s, kind="update_digest", dedupe_key="u:3", user=u, ctx=sample_contexts()["update_digest"])
    hist = c.get("/api/me/email-history?page_size=50", headers=h).json()
    kinds = [i["kind"] for i in hist["items"]]
    assert hist["total"] == 4 and kinds[0] == "update_digest" and set(kinds) == {"update_digest", "update_failed", "welcome", "verify_email"}
    top = hist["items"][0]
    assert top["status"] == "retrying" and top["label"] == "Summary" and "try" in top["note"]
    assert all(i["to_email"] == "un@x.test" for i in hist["items"])
    assert not any(re.search(r"\b\d{6}\b", i["subject"]) for i in hist["items"])           # codes never in history
    assert c.get("/api/me/email-history").status_code == 401


def test_summary_emails_once_per_period_in_owner_time_zone(env):
    from datetime import datetime
    from chatbot_ai.platform.digest import digest_period, send_digests
    from chatbot_ai.platform.models import Conversation, User
    c, outbox = env
    # Monday 21 Dec 2026, 08:30 in India = 03:00 UTC: the weekly period that just ended is Mon 14 -> Mon 21, 08:00 IST
    now = datetime(2026, 12, 21, 3, 0)
    start, end, pid = digest_period("weekly", "Asia/Kolkata", now)
    assert (start, end, pid) == (datetime(2026, 12, 14, 2, 30), datetime(2026, 12, 21, 2, 30), "weekly:2026-12-21")
    assert digest_period("daily", "Asia/Kolkata", datetime(2026, 12, 21, 2, 0))[2] == "daily:2026-12-20"   # 07:30: yesterday's
    assert digest_period("off", "UTC", now) is None
    h = signup(c, outbox, "dg@x.test")
    bid = ready_bot(c, h)
    with pdb.SessionLocal() as s:
        u = s.scalar(select(User).where(User.email == "dg@x.test"))
        u.timezone, u.created_at = "Asia/Kolkata", datetime(2026, 12, 1)
        s.get(Chatbot, bid).created_at = datetime(2026, 12, 1)
        s.add(CrawlExecution(chatbot_id=bid, trigger="scheduled", status="completed", pages_new=2, pages_updated=3,
                             started_at=datetime(2026, 12, 18), completed_at=datetime(2026, 12, 18, 0, 5)))
        s.add(CrawlExecution(chatbot_id=bid, trigger="scheduled", status="failed", error="Your website didn't respond in time.",
                             started_at=datetime(2026, 12, 19), completed_at=datetime(2026, 12, 19, 0, 5)))
        s.add(Conversation(chatbot_id=bid, visitor_id="v1", started_at=datetime(2026, 12, 18, 9)))
        s.add(Conversation(chatbot_id=bid, visitor_id="v2", started_at=datetime(2026, 12, 10, 9)))   # before the period
        s.commit()
    n = len(outbox)
    assert send_digests(now) == 1 and send_digests(now) == 0                       # once per period
    mail = outbox[n]
    assert mail["subject"] == "Your weekly summary: 1 conversation, 2 updates"
    assert "Mon 14 Dec 2026, 08:00 IST" in mail["text"] and "1 didn't finish" in mail["text"]
    assert "Your website didn't respond in time." in mail["text"]
    assert send_digests(datetime(2026, 12, 22, 3, 0)) == 0                         # next Tuesday: weekly not due
    c.put("/api/me/notifications", headers=h, json={"prefs": {"update_digest": "off"}})
    assert send_digests(datetime(2026, 12, 28, 3, 0)) == 0


def test_still_setting_up_email_once(env):
    from chatbot_ai.platform.digest import notify_slow_setups
    c, outbox = env
    h = signup(c, outbox, "slow@x.test")
    b = c.post("/api/chatbots", headers=h, json={"website_url": "https://slow.test/", "name": "Slow"}).json()
    assert outbox[-1]["subject"] == "“Slow” was created. Setup has started"
    assert notify_slow_setups() == 0
    with pdb.SessionLocal() as s:
        ex = s.scalar(select(CrawlExecution).where(CrawlExecution.chatbot_id == b["id"]))
        ex.status, ex.started_at, ex.current_stage, ex.pages_discovered = "running", pdb.utcnow() - timedelta(minutes=15), "discover", 30
        s.commit()
    assert notify_slow_setups() == 1 and notify_slow_setups() == 0
    assert outbox[-1]["subject"] == "Still setting up “Slow”" and "Pages found" in outbox[-1]["text"]
