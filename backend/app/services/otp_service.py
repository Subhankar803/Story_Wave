"""OTP generation, storage, verification, and Google Apps Script email dispatch."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.models.otp import EmailOTP

MAX_OTP_ATTEMPTS = 5


def _hash_otp(email: str, purpose: str, code: str) -> str:
    raw = f"{email.strip().lower()}:{purpose.strip().lower()}:{code.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def create_and_send_otp(db: Session, email: str, purpose: str, name: str = "") -> str:
    """Create a 6-digit OTP in DB and send via configured Apps Script webhook.

    Returns 'email' when dispatched to Apps Script, or 'demo' when webhook URL is unset.
    """
    norm_email = email.strip().lower()
    norm_purpose = purpose.strip().lower()
    code = f"{secrets.randbelow(900000) + 100000}"

    # Demo account always uses demo flow without external email dispatch
    if norm_email == settings.DEMO_EMAIL.lower():
        return "demo"

    # Invalidate previous unused codes for this email & purpose
    db.execute(
        update(EmailOTP)
        .where(
            EmailOTP.email == norm_email,
            EmailOTP.purpose == norm_purpose,
            EmailOTP.used == False,  # noqa: E712
        )
        .values(used=True)
    )

    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
    record = EmailOTP(
        email=norm_email,
        purpose=norm_purpose,
        code_hash=_hash_otp(norm_email, norm_purpose, code),
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()

    webhook_url = (settings.OTP_WEBHOOK_URL or "").strip().strip('"').strip("'")
    if not webhook_url:
        logger.info(f"[DEV OTP] {norm_purpose} code for {norm_email}: {code} (OTP_WEBHOOK_URL not set)")
        return "demo"

    payload = {
        "secret": (settings.OTP_WEBHOOK_SECRET or "").strip(),
        "email": norm_email,
        "otp": code,
        "purpose": norm_purpose,
        "name": name or norm_email.split("@")[0],
    }

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (compatible; StoryWave-Mailer/1.0)",
    }

    # Google Apps Script Web Apps return a 302 redirect on POST; follow_redirects=True is required.
    resp = httpx.post(webhook_url, json=payload, headers=headers, follow_redirects=True, timeout=15.0)
    if resp.status_code >= 400:
        raise RuntimeError(f"Apps Script webhook returned HTTP {resp.status_code}")

    try:
        body = resp.json()
    except ValueError:
        preview = (resp.text or "")[:200].replace("\n", " ")
        raise RuntimeError(
            f"Apps Script returned non-JSON HTTP {resp.status_code} (redirected_host={resp.url.host}): {preview}"
        )

    if not isinstance(body, dict) or body.get("ok") is not True:
        err_msg = body.get("error") if isinstance(body, dict) else "Invalid response from Apps Script"
        raise RuntimeError(err_msg or "Apps Script email dispatch returned ok=false")

    logger.info(f"Sent {norm_purpose} OTP email via Apps Script to {norm_email}")
    return "email"


def verify_otp_code(db: Session, email: str, purpose: str, otp: str, consume: bool = True) -> bool:
    """Verify a submitted 6-digit OTP against otp_codes table (or demo fallback)."""
    norm_email = email.strip().lower()
    norm_purpose = purpose.strip().lower()
    clean_otp = str(otp or "").strip()

    if not clean_otp:
        return False

    # Built-in demo user convenience
    if norm_email == settings.DEMO_EMAIL.lower() and clean_otp == "123456":
        return True

    record = db.scalar(
        select(EmailOTP)
        .where(
            EmailOTP.email == norm_email,
            EmailOTP.purpose == norm_purpose,
            EmailOTP.used == False,  # noqa: E712
        )
        .order_by(EmailOTP.created_at.desc())
    )

    if record:
        now = datetime.now(timezone.utc)
        if _as_utc(record.expires_at) < now or record.attempts >= MAX_OTP_ATTEMPTS:
            record.used = True
            db.commit()
            return False

        expected_hash = _hash_otp(norm_email, norm_purpose, clean_otp)
        if hmac.compare_digest(record.code_hash, expected_hash):
            if consume:
                record.used = True
                db.commit()
            return True

        record.attempts += 1
        if record.attempts >= MAX_OTP_ATTEMPTS:
            record.used = True
        db.commit()
        return False

    # Allow 123456 only when no real webhook is configured (local dev / automated tests)
    if not (settings.OTP_WEBHOOK_URL or "").strip() and clean_otp == "123456":
        return True

    return False
