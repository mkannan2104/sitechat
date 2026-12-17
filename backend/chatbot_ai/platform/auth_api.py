"""Account API: register -> emailed code -> verify; sign-in with password + emailed code; forgot/reset password;
profile, time zone, email settings, delivery history and unsubscribe links."""
from __future__ import annotations
import hmac
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from ..config import settings
from .db import get_db, utcnow
from .email import notify, read_unsubscribe_token
from .email_templates import CATEGORY_LABELS, device_label, label_for
from .models import DEFAULT_NOTIFICATIONS, DIGEST_CHOICES, AuthSession, Chatbot, Notification, OtpCode, User
from .schedule import valid_timezone
from .security import (EMAIL_RE, client_ip, create_session, current_session, current_user, hash_password, hit, new_otp,
                       password_problem, revoke_all_sessions, sha256, verify_password)

router = APIRouter(prefix="/api", tags=["account"])


def _email(v: str) -> str:
    v = (v or "").strip().lower()
    if not EMAIL_RE.match(v) or len(v) > 254:
        raise HTTPException(422, "Enter a valid email address.")
    return v


def _pw(v: str) -> None:
    p = password_problem(v or "")
    if p:
        raise HTTPException(422, p)


def _limit(db, key: str, limit: int, window: int, msg="Too many attempts. Please wait a few minutes and try again."):
    if not hit(db, key, limit, window):
        raise HTTPException(429, msg)


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "email_verified": bool(u.email_verified_at),
            "timezone": u.timezone or "UTC", "created_at": u.created_at.isoformat() + "Z",
            "notification_prefs": {**DEFAULT_NOTIFICATIONS, **(u.notification_prefs or {})}}


def _who(request: Request | None) -> dict:
    """When / which device / which IP, for security emails."""
    return {"when": utcnow(), "device": device_label(request.headers.get("user-agent") if request else ""),
            "ip": client_ip(request) if request else ""}


def _set_timezone(user: User, tz: str | None, only_if_unset: bool = False) -> None:
    if tz and valid_timezone(tz) and not (only_if_unset and (user.timezone or "UTC") != "UTC"):
        user.timezone = tz


OTP_KIND = {"verify_email": "verify_email", "reset_password": "password_reset", "login": "login_code"}


def _send_otp(db: Session, user: User, purpose: str, request: Request | None = None) -> dict:
    """Create + email a fresh one-time code. Enforces the resend cooldown. Older codes for the purpose are invalidated."""
    last = db.scalar(select(OtpCode).where(OtpCode.user_id == user.id, OtpCode.purpose == purpose).order_by(OtpCode.id.desc()))
    now = utcnow()
    if last and (now - last.created_at).total_seconds() < settings.otp_resend_cooldown_s:
        wait = settings.otp_resend_cooldown_s - int((now - last.created_at).total_seconds())
        raise HTTPException(429, f"Please wait {wait} seconds before asking for another code.", headers={"Retry-After": str(wait)})
    db.execute(update(OtpCode).where(OtpCode.user_id == user.id, OtpCode.purpose == purpose, OtpCode.consumed_at.is_(None))
               .values(consumed_at=now))
    code = new_otp()
    otp = OtpCode(user_id=user.id, purpose=purpose, code_hash=sha256(f"{user.id}:{purpose}:{code}"),
                  expires_at=now + timedelta(minutes=settings.otp_ttl_minutes))
    db.add(otp); db.commit()
    st = notify(db, kind=OTP_KIND[purpose], dedupe_key=f"otp:{otp.id}:{otp.code_hash[:16]}", user=user,
                ctx={"code": code, "expires_minutes": settings.otp_ttl_minutes, "expires_at": otp.expires_at, **_who(request)})
    if st == "failed":                       # nothing was delivered: drop the code so the resend cooldown does not apply
        db.delete(otp); db.commit()
        raise HTTPException(502, "We could not send the email right now. Please try again shortly.")
    return {"sent": True, "expires_in": settings.otp_ttl_minutes * 60, "resend_after": settings.otp_resend_cooldown_s}


def _check_otp(db: Session, user: User, purpose: str, code: str) -> None:
    now = utcnow()
    otp = db.scalar(select(OtpCode).where(OtpCode.user_id == user.id, OtpCode.purpose == purpose, OtpCode.consumed_at.is_(None))
                    .order_by(OtpCode.id.desc()))
    if not otp:
        raise HTTPException(400, "This code is no longer valid. Please ask for a new one.")
    if otp.expires_at < now:
        raise HTTPException(400, "This code has expired. Please ask for a new one.")
    # Reserve an attempt in SQL before comparing, so parallel guesses can never exceed the limit.
    used = db.execute(update(OtpCode).where(OtpCode.id == otp.id, OtpCode.consumed_at.is_(None),
                                            OtpCode.attempts < settings.otp_max_attempts)
                      .values(attempts=OtpCode.attempts + 1).returning(OtpCode.attempts)).scalar_one_or_none()
    db.commit()
    if used is None:
        raise HTTPException(400, "Too many incorrect tries. Please ask for a new code.")
    if not hmac.compare_digest(otp.code_hash, sha256(f"{user.id}:{purpose}:{(code or '').strip()}")):
        left = settings.otp_max_attempts - used
        raise HTTPException(400, f"That code isn't right. You have {left} {'tries' if left != 1 else 'try'} left." if left else
                            "Too many incorrect tries. Please ask for a new code.")
    # Consume exactly once, even if the same code is submitted twice at the same moment.
    consumed = db.execute(update(OtpCode).where(OtpCode.id == otp.id, OtpCode.consumed_at.is_(None))
                          .values(consumed_at=now)).rowcount
    db.commit()
    if consumed != 1:
        raise HTTPException(400, "This code has already been used. Please ask for a new one.")


# ---------------------------------------------------------------- schemas
class RegisterReq(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str
    password: str
    timezone: str | None = Field(default=None, max_length=64)


class EmailReq(BaseModel):
    email: str


class VerifyReq(BaseModel):
    email: str
    code: str = Field(min_length=6, max_length=6)
    timezone: str | None = Field(default=None, max_length=64)


class LoginReq(BaseModel):
    email: str
    password: str
    timezone: str | None = Field(default=None, max_length=64)


class ResetReq(BaseModel):
    email: str
    code: str = Field(min_length=6, max_length=6)
    password: str


class ProfileReq(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    timezone: str | None = Field(default=None, max_length=64)


class PasswordReq(BaseModel):
    current_password: str
    new_password: str


class PrefsReq(BaseModel):
    prefs: dict[str, bool | str]


class DeleteReq(BaseModel):
    password: str


# ---------------------------------------------------------------- endpoints
@router.post("/auth/register", status_code=201)
def register(req: RegisterReq, request: Request, db: Session = Depends(get_db)):
    email = _email(req.email); _pw(req.password)
    _limit(db, f"register:{client_ip(request)}", 10, 3600)
    name = req.name.strip()
    if not name:
        raise HTTPException(422, "Enter your name.")
    user = db.scalar(select(User).where(User.email == email))
    if user and user.email_verified_at:
        raise HTTPException(409, "An account with this email already exists. Sign in instead.")
    if user:                                   # unverified re-registration: refresh details, resend code
        user.name, user.password_hash = name, hash_password(req.password)
    else:
        user = User(email=email, name=name, password_hash=hash_password(req.password), notification_prefs=dict(DEFAULT_NOTIFICATIONS))
        db.add(user)
    _set_timezone(user, req.timezone)
    db.commit()
    try:
        info = _send_otp(db, user, "verify_email", request)
    except HTTPException as e:
        if e.status_code != 429:
            raise
        info = {"sent": False, "resend_after": int(e.headers.get("Retry-After", 60)), "expires_in": settings.otp_ttl_minutes * 60}
    return {"email": email, **info}


@router.post("/auth/resend-otp")
def resend_otp(req: EmailReq, request: Request, db: Session = Depends(get_db)):
    email = _email(req.email)
    _limit(db, f"otp:{email}", 6, 3600, "Too many codes requested. Try again in an hour.")
    user = db.scalar(select(User).where(User.email == email))
    if not user or user.email_verified_at:     # do not reveal whether the account exists
        return {"sent": True, "expires_in": settings.otp_ttl_minutes * 60, "resend_after": settings.otp_resend_cooldown_s}
    return _send_otp(db, user, "verify_email", request)


@router.post("/auth/verify-email")
def verify_email(req: VerifyReq, request: Request, db: Session = Depends(get_db)):
    email = _email(req.email)
    _limit(db, f"verify:{email}", 20, 3600)
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        raise HTTPException(400, "This code is no longer valid. Please ask for a new one.")
    if user.email_verified_at:
        raise HTTPException(409, "This email is already verified. Sign in instead.")
    _check_otp(db, user, "verify_email", req.code)
    user.email_verified_at = utcnow()
    _set_timezone(user, req.timezone)
    db.commit()
    notify(db, kind="welcome", dedupe_key=f"welcome:{user.id}", user=user)
    return {"token": create_session(db, user, request), "user": user_out(user)}


@router.post("/auth/login")
def login(req: LoginReq, request: Request, db: Session = Depends(get_db)):
    """Step 1 of signing in: check the password, then email a sign-in code (step 2 is /auth/login/verify)."""
    email = _email(req.email)
    _limit(db, f"login:{email}", 10, 900)
    _limit(db, f"login-ip:{client_ip(request)}", 50, 900)
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(req.password or "", user.password_hash):
        raise HTTPException(401, "Incorrect email or password.")
    if not user.email_verified_at:
        try:
            _send_otp(db, user, "verify_email", request)
        except HTTPException:
            pass
        raise HTTPException(403, "Verify your email to continue. We sent you a new code.")
    _set_timezone(user, req.timezone, only_if_unset=True); db.commit()
    try:
        info = _send_otp(db, user, "login", request)
    except HTTPException as e:
        if e.status_code != 429:
            raise
        # a code was sent moments ago (e.g. the form was submitted twice): that code still works
        info = {"sent": False, "expires_in": settings.otp_ttl_minutes * 60, "resend_after": int(e.headers.get("Retry-After", 60))}
    return {"otp_required": True, "email": email, "expires_in": info["expires_in"], "resend_after": info["resend_after"]}


@router.post("/auth/login/verify")
def login_verify(req: VerifyReq, request: Request, db: Session = Depends(get_db)):
    """Step 2 of signing in: the emailed code. Starts the session."""
    email = _email(req.email)
    _limit(db, f"login-verify:{email}", 20, 3600)
    user = db.scalar(select(User).where(User.email == email))
    if not user or not user.email_verified_at:
        raise HTTPException(400, "This code is no longer valid. Please sign in again.")
    _check_otp(db, user, "login", req.code)
    _set_timezone(user, req.timezone, only_if_unset=True); db.commit()
    return {"token": create_session(db, user, request), "user": user_out(user)}


@router.post("/auth/login/resend")
def login_resend(req: EmailReq, request: Request, db: Session = Depends(get_db)):
    """Send a new sign-in code. Only works after the password was entered recently, so nobody can flood an inbox."""
    email = _email(req.email)
    _limit(db, f"login-resend:{email}", 6, 3600, "Too many codes requested. Try again in an hour.")
    generic = {"sent": True, "expires_in": settings.otp_ttl_minutes * 60, "resend_after": settings.otp_resend_cooldown_s}
    user = db.scalar(select(User).where(User.email == email))
    if not user or not user.email_verified_at:
        return generic
    pending = db.scalar(select(OtpCode.id).where(OtpCode.user_id == user.id, OtpCode.purpose == "login",
                                                 OtpCode.consumed_at.is_(None), OtpCode.created_at > utcnow() - timedelta(minutes=30)))
    if not pending:
        return generic                           # no sign-in in progress: don't send, and don't reveal why
    return _send_otp(db, user, "login", request)


@router.post("/auth/logout")
def logout(sess: AuthSession = Depends(current_session), db: Session = Depends(get_db)):
    s = db.get(AuthSession, sess.id); s.revoked_at = utcnow(); db.commit()
    return {"ok": True}


@router.post("/auth/forgot-password")
def forgot_password(req: EmailReq, request: Request, db: Session = Depends(get_db)):
    email = _email(req.email)
    _limit(db, f"forgot:{email}", 5, 3600, "Too many reset requests. Try again in an hour.")
    _limit(db, f"forgot-ip:{client_ip(request)}", 20, 3600)
    user = db.scalar(select(User).where(User.email == email))
    generic = {"sent": True, "expires_in": settings.otp_ttl_minutes * 60, "resend_after": settings.otp_resend_cooldown_s}
    if not user:
        return generic                          # no account enumeration
    try:
        _send_otp(db, user, "reset_password", request)
    except HTTPException as e:
        if e.status_code == 429:
            raise
    return generic


@router.post("/auth/reset-password")
def reset_password(req: ResetReq, request: Request, db: Session = Depends(get_db)):
    email = _email(req.email); _pw(req.password)
    _limit(db, f"reset:{email}", 20, 3600)
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        raise HTTPException(400, "This code is no longer valid. Please ask for a new one.")
    _check_otp(db, user, "reset_password", req.code)
    user.password_hash = hash_password(req.password)
    if not user.email_verified_at:              # proving inbox ownership also verifies the email
        user.email_verified_at = utcnow()
    db.commit()
    revoke_all_sessions(db, user.id)
    notify(db, kind="password_changed", dedupe_key=f"pwchanged:{user.id}:{utcnow().timestamp()}", user=user, ctx=_who(request))
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.patch("/me")
def update_me(req: ProfileReq, user: User = Depends(current_user), db: Session = Depends(get_db)):
    u = db.get(User, user.id)
    if req.name is not None:
        if not req.name.strip():
            raise HTTPException(422, "Enter your name.")
        u.name = req.name.strip()
    if req.timezone is not None:
        if not valid_timezone(req.timezone):
            raise HTTPException(422, "We don't recognise this time zone.")
        u.timezone = req.timezone
    db.commit()
    return user_out(u)


@router.post("/me/password")
def change_password(req: PasswordReq, request: Request, sess: AuthSession = Depends(current_session),
                    user: User = Depends(current_user), db: Session = Depends(get_db)):
    u = db.get(User, user.id)
    if not verify_password(req.current_password, u.password_hash):
        raise HTTPException(400, "Current password is incorrect.")
    _pw(req.new_password)
    if req.current_password == req.new_password:
        raise HTTPException(422, "Choose a password different from the current one.")
    u.password_hash = hash_password(req.new_password); db.commit()
    db.execute(update(AuthSession).where(AuthSession.user_id == u.id, AuthSession.id != sess.id, AuthSession.revoked_at.is_(None))
               .values(revoked_at=utcnow())); db.commit()
    notify(db, kind="account_alert", dedupe_key=f"pwchanged:{u.id}:{utcnow().timestamp()}", user=u, ctx=_who(request))
    return {"ok": True}


@router.put("/me/notifications")
def set_prefs(req: PrefsReq, user: User = Depends(current_user), db: Session = Depends(get_db)):
    u = db.get(User, user.id)
    unknown = set(req.prefs) - set(DEFAULT_NOTIFICATIONS)
    wrong = [k for k, v in req.prefs.items() if k in DEFAULT_NOTIFICATIONS and
             (v not in DIGEST_CHOICES if k == "update_digest" else not isinstance(v, bool))]
    if unknown or wrong:
        raise HTTPException(422, "We couldn't save these settings. Please refresh the page and try again.")
    u.notification_prefs = {**DEFAULT_NOTIFICATIONS, **(u.notification_prefs or {}), **req.prefs}
    db.commit()
    return user_out(u)


@router.get("/me/sessions")
def sessions(sess: AuthSession = Depends(current_session), user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuthSession).where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None),
                                                AuthSession.expires_at > utcnow()).order_by(AuthSession.last_seen_at.desc())).all()
    return [{"id": s.id, "current": s.id == sess.id, "user_agent": s.user_agent, "ip": s.ip,
             "created_at": s.created_at.isoformat() + "Z", "last_seen_at": s.last_seen_at.isoformat() + "Z"} for s in rows]


@router.post("/me/sessions/revoke-others")
def revoke_others(sess: AuthSession = Depends(current_session), user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.execute(update(AuthSession).where(AuthSession.user_id == user.id, AuthSession.id != sess.id,
                                             AuthSession.revoked_at.is_(None)).values(revoked_at=utcnow())).rowcount
    db.commit()
    return {"revoked": n}


@router.delete("/me")
def delete_account(req: DeleteReq, user: User = Depends(current_user), db: Session = Depends(get_db)):
    u = db.get(User, user.id)
    if not verify_password(req.password, u.password_hash):
        raise HTTPException(400, "Password is incorrect.")
    now = utcnow()
    for bot in db.scalars(select(Chatbot).where(Chatbot.user_id == u.id)).all():
        bot.deleted_at = now                     # worker purges vectors/files, then rows
    db.commit()
    revoke_all_sessions(db, u.id)
    notify(db, kind="account_deleted", dedupe_key=f"deleted:{u.id}", user=u, ctx={"when": now})
    # anonymise the login so the email can register again; chatbots are purged by the worker
    u.email = f"deleted+{u.id}+{int(now.timestamp())}@invalid.local"
    u.password_hash, u.email_verified_at = "!", None
    db.commit()
    return {"ok": True}


class ContactReq(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=10, max_length=5000)


@router.post("/contact")
def contact(req: ContactReq, request: Request, db: Session = Depends(get_db)):
    email = _email(req.email)
    _limit(db, f"contact:{client_ip(request)}", 5, 3600, "Too many messages. Please try again later.")
    to = settings.contact_email or settings.smtp_from_email
    st = notify(db, kind="contact", dedupe_key=f"contact:{sha256(email + req.subject + req.message)}", to=to,
                ctx={"from_name": req.name.strip(), "from_email": email, "subject": req.subject.strip(), "message": req.message})
    if st == "failed":
        raise HTTPException(502, "We could not send your message right now. Please try again shortly.")
    return {"ok": True}


# ---------------------------------------------------------------- delivery history
HISTORY_NOTES = {
    "retrying": "We couldn't deliver this yet. We'll keep trying automatically.",
    "failed": "We couldn't deliver this email. Please check that your inbox can receive mail.",
    "skipped": "Not sent, because this type of email is turned off in your settings.",
}


def _history_status(n: Notification) -> str:
    if n.status == "failed" and n.next_attempt_at is not None:
        return "retrying"
    return n.status


@router.get("/me/email-history")
def email_history(page: int = 1, page_size: int = 20, user: User = Depends(current_user), db: Session = Depends(get_db)):
    page, page_size = max(1, page), min(max(1, page_size), 100)
    q = select(Notification).where(Notification.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(Notification.created_at.desc(), Notification.id.desc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    items = []
    for n in rows:
        st = _history_status(n)
        items.append({"id": n.id, "kind": n.kind, "label": label_for(n.kind), "subject": n.subject, "to_email": n.to_email,
                      "status": st, "attempts": n.attempts, "created_at": n.created_at.isoformat() + "Z",
                      "sent_at": n.sent_at.isoformat() + "Z" if n.sent_at else None, "note": HISTORY_NOTES.get(st, "")})
    return {"items": items, "total": total, "page": page, "page_size": page_size}


# ---------------------------------------------------------------- unsubscribe links (no sign-in needed)
def _mask(email: str) -> str:
    local, _, domain = email.partition("@")
    return (local[:2] + "•" * max(1, len(local) - 2)) + "@" + domain


def _unsub(db: Session, token: str) -> tuple[User, str]:
    got = read_unsubscribe_token(db, token)
    if not got:
        raise HTTPException(400, "This unsubscribe link isn't valid any more. You can change your emails in your email settings.")
    return got


def _subscribed(user: User, category: str) -> bool:
    v = {**DEFAULT_NOTIFICATIONS, **(user.notification_prefs or {})}.get(category)
    return v != "off" if isinstance(v, str) else bool(v)


@router.get("/email/unsubscribe")
def unsubscribe_info(token: str, request: Request, db: Session = Depends(get_db)):
    _limit(db, f"unsub-ip:{client_ip(request)}", 60, 3600)
    user, category = _unsub(db, token)
    return {"email_masked": _mask(user.email), "category": category, "label": CATEGORY_LABELS[category],
            "subscribed": _subscribed(user, category)}


@router.post("/email/unsubscribe")
def unsubscribe(token: str, request: Request, db: Session = Depends(get_db)):
    """Also the one-click target of the List-Unsubscribe header (mail apps POST here)."""
    _limit(db, f"unsub-ip:{client_ip(request)}", 60, 3600)
    user, category = _unsub(db, token)
    prefs = {**DEFAULT_NOTIFICATIONS, **(user.notification_prefs or {})}
    prefs[category] = "off" if category == "update_digest" else False
    user.notification_prefs = prefs
    db.commit()
    return {"ok": True, "label": CATEGORY_LABELS[category]}
