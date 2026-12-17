from __future__ import annotations
import hashlib, hmac, re, secrets, time
from datetime import timedelta
from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import case, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..config import settings
from .db import get_db, utcnow
from .models import AuthSession, RateHit, User

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")


# ---------------------------------------------------------------- passwords (scrypt, stdlib)
def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, dk = stored.split("$")
        calc = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=len(bytes.fromhex(dk)))
        return hmac.compare_digest(calc.hex(), dk)
    except Exception:
        return False


def password_problem(pw: str) -> str | None:
    if len(pw) < 8:
        return "Password must be at least 8 characters."
    if len(pw) > 128:
        return "Password must be at most 128 characters."
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Password must contain at least one letter and one number."
    return None


def sha256(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()


def new_otp() -> str:
    return f"{secrets.randbelow(10**6):06d}"


# ---------------------------------------------------------------- rate limiting (DB-backed fixed windows)
def hit(db: Session, key: str, limit: int, window_s: int) -> bool:
    """Count one event; returns False when the limit for this window is exceeded.

    Atomic under concurrency: one UPDATE ... RETURNING increments (or restarts an expired window) in the
    database, so parallel requests can neither lose counts nor collide on the first insert. It runs in its own
    short transaction on the session's engine and never touches the caller's unit of work."""
    now = time.time()
    expired = RateHit.window_start <= now - window_s
    bump = (update(RateHit).where(RateHit.key == key)
            .values(count=case((expired, 1), else_=RateHit.count + 1),
                    window_start=case((expired, now), else_=RateHit.window_start))
            .returning(RateHit.count))
    bind = db.get_bind()
    for _ in range(3):
        with bind.begin() as conn:
            count = conn.execute(bump).scalar_one_or_none()
        if count is not None:
            return count <= limit
        try:
            with bind.begin() as conn:
                conn.execute(insert(RateHit).values(key=key, window_start=now, count=1))
            return 1 <= limit
        except IntegrityError:          # another request created the row first: count on it
            continue
    raise RuntimeError(f"rate limiter could not record {key!r}")


def client_ip(request: Request) -> str:
    if settings.proxy_secret and hmac.compare_digest(request.headers.get("x-proxy-secret", ""), settings.proxy_secret):
        return request.headers.get("x-real-ip", "")[:64] or (request.client.host if request.client else "")
    return request.client.host if request.client else ""


# ---------------------------------------------------------------- sessions
def create_session(db: Session, user: User, request: Request) -> str:
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(user_id=user.id, token_hash=sha256(token), expires_at=utcnow() + timedelta(days=settings.session_days),
                       user_agent=(request.headers.get("user-agent") or "")[:300], ip=client_ip(request)))
    db.commit()
    return token


def revoke_all_sessions(db: Session, user_id: int) -> None:
    db.execute(update(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None)).values(revoked_at=utcnow()))
    db.commit()


def current_session(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> AuthSession:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Please sign in to continue.")
    s = db.scalar(select(AuthSession).where(AuthSession.token_hash == sha256(authorization[7:].strip())))
    now = utcnow()
    if not s or s.revoked_at or s.expires_at < now:
        raise HTTPException(401, "You were signed out. Please sign in again.")
    if (now - s.last_seen_at).total_seconds() > 300:                       # sliding expiry, cheap
        s.last_seen_at, s.expires_at = now, now + timedelta(days=settings.session_days)
        db.commit()
    return s


def current_user(sess: AuthSession = Depends(current_session), db: Session = Depends(get_db)) -> User:
    user = db.get(User, sess.user_id)
    if not user:
        raise HTTPException(401, "Please sign in again.")
    if not user.email_verified_at:
        raise HTTPException(403, "Please verify your email address to continue.")
    return user
