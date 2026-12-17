"""Sending email: SMTP delivery, retries, delivery history, unsubscribe links. The emails themselves are built in\nemail_templates.py. Every email has a dedupe key: the same event is never emailed twice."""
from __future__ import annotations
import base64, hashlib, hmac, html, logging, os, secrets, smtplib, socket, ssl, time
from datetime import timedelta
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..config import settings
from .db import SessionLocal, utcnow
from .email_templates import CATEGORY_LABELS, TEMPLATES, TemplateError, render, render_fallback
from .models import DEFAULT_NOTIFICATIONS, Notification, User

log = logging.getLogger("chatbot_ai.email")

# one-time codes expire within minutes and the user is told at once when sending fails, so they are never retried later
NO_LATER_RETRY = {"verify_email", "password_reset", "login_code"}
RETRY_DELAYS_MIN = [1, 5, 15, 60, 180]          # background retries after the first failed send (about 4.5 h in total)


class EmailConfigError(RuntimeError):
    """The SMTP settings themselves are wrong (bad login, refused sender): retrying will not help."""


def is_local_catcher() -> bool:
    """True while emails go to the local Mailpit inbox instead of real mailboxes."""
    return settings.smtp_host in ("127.0.0.1", "localhost") and settings.smtp_port == 1025


def _transient(e: Exception) -> bool:
    if isinstance(e, smtplib.SMTPAuthenticationError):
        return False
    if isinstance(e, smtplib.SMTPResponseException):
        return 400 <= e.smtp_code < 500             # 4xx = try again later; 5xx = permanent
    if isinstance(e, smtplib.SMTPRecipientsRefused):
        return all(400 <= code < 500 for code, _ in e.recipients.values())
    return isinstance(e, (OSError, socket.timeout, smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError))


def send_raw(to: str, subject: str, text: str, html_body: str, headers: dict | None = None) -> None:
    msg = EmailMessage()
    msg["Subject"], msg["To"] = subject, to
    msg["From"] = formataddr((settings.smtp_from_name, settings.smtp_from_email))
    msg["Message-ID"] = make_msgid(domain=settings.smtp_from_email.split("@")[-1])
    msg["Date"] = formatdate(localtime=True)
    msg["Auto-Submitted"] = "auto-generated"
    if settings.smtp_reply_to and settings.smtp_reply_to != to:
        msg["Reply-To"] = settings.smtp_reply_to
    for k, v in (headers or {}).items():
        msg[k] = v
    msg.set_content(text)
    msg.add_alternative(html_body, subtype="html")
    if settings.smtp_security == "ssl":
        s = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20, context=ssl.create_default_context())
    else:
        s = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
        if settings.smtp_security == "starttls":
            s.starttls(context=ssl.create_default_context())
    with s:
        if settings.smtp_username:
            s.login(settings.smtp_username, settings.smtp_password)
        s.send_message(msg)


def _deliver(to: str, subject: str, text: str, html_body: str, tries: int = 3, headers: dict | None = None) -> None:
    """Send with quick retries for temporary failures (network blips, 4xx greylisting)."""
    for i in range(tries):
        try:
            return send_raw(to, subject, text, html_body, headers)
        except Exception as e:
            if not _transient(e) or i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


# ------------------------------------------------------------------ unsubscribe links
def _unsubscribe_key() -> bytes:
    """Secret for signing unsubscribe links. Created once in the data folder (no setting needed), readable only by us."""
    p = settings.data_dir / "email_unsubscribe.key"
    try:
        return bytes.fromhex(p.read_text().strip())
    except FileNotFoundError:
        pass
    try:
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_hex(32))
    except FileExistsError:                      # another process created it first
        pass
    return bytes.fromhex(p.read_text().strip())


def _sig(user_id: int, category: str, email: str) -> str:
    mac = hmac.new(_unsubscribe_key(), f"{user_id}.{category}.{email.lower()}".encode(), hashlib.sha256).digest()[:18]
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def unsubscribe_token(user: User, category: str) -> str:
    """Link token for one person and one kind of email. Stops working if the account's email address changes."""
    return f"{user.id}.{category}.{_sig(user.id, category, user.email)}"


def read_unsubscribe_token(db: Session, token: str) -> tuple[User, str] | None:
    """(user, category) for a valid token, else None."""
    try:
        uid, category, sig = (token or "").split(".", 2)
        user = db.get(User, int(uid))
    except (ValueError, TypeError):
        return None
    if user is None or not user.email_verified_at or category not in CATEGORY_LABELS:
        return None
    return (user, category) if hmac.compare_digest(sig, _sig(user.id, category, user.email)) else None


def unsubscribe_url(user: User, category: str) -> str:
    return f"{settings.app_url.rstrip('/')}/unsubscribe?token={unsubscribe_token(user, category)}"


def _list_headers(user: User | None, kind: str) -> dict:
    """One-click unsubscribe headers (RFC 8058), so mail apps can show their own "Unsubscribe" button."""
    t = TEMPLATES.get(kind)
    if user is None or t is None or not t.category:
        return {}
    api = f"{settings.app_url.rstrip('/')}/api/email/unsubscribe?token={unsubscribe_token(user, t.category)}"
    return {"List-Unsubscribe": f"<{api}>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}


def wants(user: User, category: str | None) -> bool:
    """Whether this person's email settings allow this kind of email."""
    if not category:
        return True
    v = {**DEFAULT_NOTIFICATIONS, **(user.notification_prefs or {})}.get(category, True)
    return v != "off" if isinstance(v, str) else bool(v)


# ------------------------------------------------------------------ sending
def notify(db: Session, *, kind: str, dedupe_key: str, user: User | None = None, to: str | None = None,
           ctx: dict | None = None) -> str:
    """Render the template for `kind` and send it at most once per dedupe_key.

    Returns sent | skipped | duplicate | failed. Emails the person turned off are skipped; everything else is
    recorded in the delivery history, and failed sends are retried later by the worker (except one-time codes).
    """
    t = TEMPLATES.get(kind)
    if t is None:
        raise TemplateError(f"no email template named '{kind}'")
    if user is not None and not wants(user, t.category):
        return "skipped"
    to = to or (user.email if user else None)
    if not to:
        raise TemplateError(f"email '{kind}' has no recipient")
    ctx = {"tz": getattr(user, "timezone", None) or "UTC", **(ctx or {})}
    unsub = unsubscribe_url(user, t.category) if (user is not None and t.category) else None
    name = user.name if user is not None else None
    try:
        em = render(kind, ctx, name=name, unsubscribe_url=unsub)
    except TemplateError:
        if not t.fallback_ok:
            raise
        log.exception("email '%s' could not be built; sending the general version instead", kind)
        em = render_fallback(kind, name=name, unsubscribe_url=unsub)
    n = Notification(user_id=user.id if user else None, kind=kind, dedupe_key=dedupe_key[:200], to_email=to,
                     subject=em.subject[:300])
    db.add(n)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return "duplicate"
    n.attempts = 1
    try:
        _deliver(to, em.subject, em.text, em.html, headers=_list_headers(user, kind))
        n.status, n.sent_at = "sent", utcnow()
    except Exception as e:
        log.error("email '%s' to %s failed: %s", kind, to, e)
        n.status, n.error = "failed", f"{type(e).__name__}: {e}"[:500]
        if kind not in NO_LATER_RETRY:          # keep the message so the worker can deliver it later
            n.text_body, n.html_body = em.text, em.html
            n.next_attempt_at = utcnow() + timedelta(minutes=RETRY_DELAYS_MIN[0])
    db.commit()
    return n.status


def retry_failed(limit: int = 20) -> dict:
    """Called by the worker: re-send failed notifications whose retry time has come. Returns counts."""
    out = {"sent": 0, "failed": 0}
    now = utcnow()
    with SessionLocal() as db:
        due = db.scalars(select(Notification).where(Notification.status == "failed", Notification.next_attempt_at.is_not(None),
                                                    Notification.next_attempt_at <= now).order_by(Notification.id).limit(limit)).all()
        for n in due:
            # claim it atomically: if several workers run, only one sends each email
            claimed = db.execute(update(Notification).where(
                Notification.id == n.id, Notification.status == "failed", Notification.next_attempt_at == n.next_attempt_at)
                .values(next_attempt_at=None, attempts=Notification.attempts + 1)).rowcount
            db.commit()
            if claimed != 1:
                continue
            db.refresh(n)
            try:
                owner = db.get(User, n.user_id) if n.user_id else None
                _deliver(n.to_email, n.subject, n.text_body or "", n.html_body or "", tries=1, headers=_list_headers(owner, n.kind))
                n.status, n.sent_at, n.error, n.next_attempt_at = "sent", utcnow(), None, None
                n.text_body = n.html_body = None
                out["sent"] += 1
                log.info("email %s to %s delivered on attempt %d", n.kind, n.to_email, n.attempts)
            except Exception as e:
                n.error = f"{type(e).__name__}: {e}"[:500]
                step = n.attempts - 1                 # attempts already made after the first
                if step < len(RETRY_DELAYS_MIN):
                    n.next_attempt_at = utcnow() + timedelta(minutes=RETRY_DELAYS_MIN[step])
                else:
                    n.next_attempt_at = None          # give up; stays visible as failed
                    n.text_body = n.html_body = None
                out["failed"] += 1
                log.warning("email %s to %s retry %d failed: %s", n.kind, n.to_email, n.attempts, e)
            db.commit()
    return out


def check_connection() -> str:
    """Connect and log in to the SMTP server without sending anything. Raises with a clear message on failure."""
    try:
        if settings.smtp_security == "ssl":
            s = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15, context=ssl.create_default_context())
        else:
            s = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
            if settings.smtp_security == "starttls":
                s.starttls(context=ssl.create_default_context())
        with s:
            if settings.smtp_username:
                s.login(settings.smtp_username, settings.smtp_password)
            s.noop()
    except smtplib.SMTPAuthenticationError as e:
        raise EmailConfigError(f"login rejected by {settings.smtp_host} ({e.smtp_code}). Check the username/password; "
                               "Gmail and Outlook need an app password, not your normal password.") from e
    except ssl.SSLError as e:
        raise EmailConfigError(f"TLS failed ({e}). Port 465 needs SMTP_SECURITY=ssl; port 587 needs starttls.") from e
    except (OSError, smtplib.SMTPException) as e:
        raise EmailConfigError(f"cannot reach {settings.smtp_host}:{settings.smtp_port} ({type(e).__name__}: {e})") from e
    return f"{settings.smtp_host}:{settings.smtp_port} ({settings.smtp_security}{', authenticated' if settings.smtp_username else ''})"


def esc(v) -> str:
    return html.escape(str(v))
