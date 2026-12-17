"""Background worker: runs crawl executions and the crawl scheduler. Independent of the API and of any browser -
users can log out and builds/schedules keep running. Run: python -m chatbot_ai.platform.worker"""
from __future__ import annotations
import asyncio, logging, shutil, signal, time
from datetime import timedelta
from sqlalchemy import delete, or_, select, update
from ..config import settings
from ..logging_setup import setup_logging
from .db import SessionLocal, init_db, utcnow
from .models import AuthSession, Chatbot, CrawlExecution, OtpCode, RateHit
from .schedule import next_run
from .sync import blank_stages, run_execution
from .email import retry_failed
from .digest import notify_slow_setups, send_digests

log = logging.getLogger("chatbot_ai.worker")
HOUSEKEEPING_EVERY_S = 3600
EMAIL_JOBS_EVERY_S = 300            # summary emails and "still setting up" checks


def enqueue(db, bot: Chatbot, trigger: str) -> CrawlExecution | None:
    """Create a queued execution unless one is already queued/running for this chatbot."""
    busy = db.scalar(select(CrawlExecution.id).where(CrawlExecution.chatbot_id == bot.id,
                                                     CrawlExecution.status.in_(("queued", "running"))))
    if busy:
        return None
    ex = CrawlExecution(chatbot_id=bot.id, trigger=trigger, stages=blank_stages())
    db.add(ex); db.commit()
    return ex


def recover() -> None:
    """A worker restart interrupts running executions: put them back in the queue (the pipeline is idempotent)."""
    with SessionLocal() as db:
        n = db.execute(update(CrawlExecution).where(CrawlExecution.status == "running")
                       .values(status="queued", stages=blank_stages(), current_stage="")).rowcount
        db.commit()
        if n:
            log.warning("re-queued %d interrupted execution(s)", n)


def claim_next() -> str | None:
    with SessionLocal() as db:
        cand = db.scalars(select(CrawlExecution.id).join(Chatbot).where(
            CrawlExecution.status == "queued", Chatbot.deleted_at.is_(None)).order_by(CrawlExecution.created_at).limit(5)).all()
        for ex_id in cand:
            got = db.execute(update(CrawlExecution).where(CrawlExecution.id == ex_id, CrawlExecution.status == "queued")
                             .values(status="running", started_at=utcnow())).rowcount
            db.commit()
            if got == 1:                       # atomic claim: safe with several workers
                return ex_id
    return None


def scheduler_tick(now=None) -> int:
    """Queue a crawl for every chatbot whose schedule is due. Returns how many were queued."""
    now = now or utcnow()
    queued = 0
    with SessionLocal() as db:
        due = db.scalars(select(Chatbot).where(Chatbot.deleted_at.is_(None), Chatbot.archived_at.is_(None),
                                               Chatbot.build_status == "ready", Chatbot.schedule_type != "off",
                                               Chatbot.schedule_paused.is_(False), Chatbot.next_crawl_at.is_not(None),
                                               Chatbot.next_crawl_at <= now)).all()
        for bot in due:
            if enqueue(db, bot, "scheduled"):
                queued += 1
                log.info("scheduled crawl queued for %s", bot.id)
            bot.next_crawl_at = next_run(bot.schedule_type, bot.schedule_cron, now, bot.schedule_timezone)
            db.commit()
    return queued


def purge_deleted() -> None:
    """Remove vectors + files of soft-deleted chatbots once nothing is running for them, then the DB rows."""
    from ..vectorstore.store import VectorStore
    with SessionLocal() as db:
        for bot in db.scalars(select(Chatbot).where(Chatbot.deleted_at.is_not(None))).all():
            if db.scalar(select(CrawlExecution.id).where(CrawlExecution.chatbot_id == bot.id, CrawlExecution.status == "running")):
                continue
            try:
                VectorStore().delete_chatbot(bot.id, "default")
            except Exception as e:
                log.warning("vector purge for %s failed (will retry): %s", bot.id, e); continue
            shutil.rmtree(settings.tenant_dir(bot.id), ignore_errors=True)
            db.delete(bot); db.commit()
            log.info("purged chatbot %s", bot.id)


def housekeeping() -> dict:
    """Prune rows that only matter for a short time, so these tables do not grow without bound."""
    now = utcnow()
    with SessionLocal() as db:
        out = {
            "rate_hits": db.execute(delete(RateHit).where(RateHit.window_start < time.time() - 2 * 86400)).rowcount,
            "otp_codes": db.execute(delete(OtpCode).where(OtpCode.expires_at < now - timedelta(days=1))).rowcount,
            "auth_sessions": db.execute(delete(AuthSession).where(or_(
                AuthSession.expires_at < now - timedelta(days=30),
                AuthSession.revoked_at < now - timedelta(days=30)))).rowcount,
        }
        db.commit()
    if any(out.values()):
        log.info("housekeeping removed %s", out)
    return out


async def _beat(hb) -> None:
    while True:                         # keep the heartbeat fresh during long executions
        hb.touch()
        await asyncio.sleep(5)


async def main() -> None:
    setup_logging("worker")
    init_db()
    recover()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    last_tick = last_housekeeping = last_email_jobs = 0.0
    log.info("worker started")
    hb = settings.run_dir / "worker.heartbeat"
    hb.parent.mkdir(parents=True, exist_ok=True)
    while not stop.is_set():
        hb.touch()
        try:
            if time.monotonic() - last_tick >= settings.scheduler_tick_s:
                last_tick = time.monotonic()
                await asyncio.to_thread(scheduler_tick)
                await asyncio.to_thread(purge_deleted)
                await asyncio.to_thread(retry_failed)
                if time.monotonic() - last_email_jobs >= EMAIL_JOBS_EVERY_S:
                    last_email_jobs = time.monotonic()
                    await asyncio.to_thread(notify_slow_setups)
                    await asyncio.to_thread(send_digests)
                if time.monotonic() - last_housekeeping >= HOUSEKEEPING_EVERY_S:
                    last_housekeeping = time.monotonic()
                    await asyncio.to_thread(housekeeping)
            ex_id = await asyncio.to_thread(claim_next)
            if ex_id:
                log.info("running execution %s", ex_id)
                beat = asyncio.create_task(_beat(hb))
                try:
                    await run_execution(ex_id)
                finally:
                    beat.cancel()
                continue
        except Exception:
            log.exception("worker loop error")
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.worker_poll_s)
        except asyncio.TimeoutError:
            pass
    log.info("worker stopped")


if __name__ == "__main__":
    asyncio.run(main())
