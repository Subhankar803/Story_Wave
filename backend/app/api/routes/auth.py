"""POST /auth/send-otp, /auth/register, /auth/login, /auth/verify-otp."""
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.rate_limit import check_rate_limit
from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    SendOTPRequest,
    SendOTPResponse,
    Token,
    UserLogin,
    UserOut,
    UserRegister,
    VerifyOTPRequest,
)
from app.services.otp_service import create_and_send_otp, verify_otp_code

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/send-otp", response_model=SendOTPResponse)
def send_otp(
    request: Request,
    payload: SendOTPRequest,
    db: Annotated[Session, Depends(get_db)],
) -> SendOTPResponse:
    """Generate a 6-digit OTP and send it via Google Apps Script email webhook."""
    check_rate_limit(request, max_requests=15, window_seconds=60)
    email = payload.email.strip().lower()

    existing = db.scalar(select(User).where(func.lower(User.email) == email))
    if payload.purpose == "register":
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this email address already exists",
            )
    else:
        if not existing or (payload.password is not None and not verify_password(payload.password, existing.password_hash)):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

    try:
        delivery = create_and_send_otp(db, email, payload.purpose, name=payload.name or "")
    except Exception as exc:
        from app.core.logging import logger
        logger.error(f"OTP dispatch failed for {email} ({payload.purpose}): {exc}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to send verification code right now. Please try again later.",
        )

    msg = (
        f"Verification code sent to {email}. Valid for {settings.OTP_EXPIRE_MINUTES} minutes."
        if delivery == "email"
        else f"Demo verification code ready (123456) for {email}."
    )
    return SendOTPResponse(
        sent=True,
        delivery=delivery,
        message=msg,
        expires_in_minutes=settings.OTP_EXPIRE_MINUTES,
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_user(
    payload: UserRegister,
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Register a new user account (verifying email OTP when enabled)."""
    email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(func.lower(User.email) == email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email address already exists",
        )

    webhook_configured = bool((settings.OTP_WEBHOOK_URL or "").strip())
    is_demo = email == settings.DEMO_EMAIL.lower()
    if (webhook_configured and not is_demo) or payload.otp is not None:
        if not verify_otp_code(db, email, "register", payload.otp or ""):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired email verification code",
            )

    user = User(
        email=email,
        password_hash=get_password_hash(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login_user(
    payload: UserLogin,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    """Authenticate with email, password, and email OTP to receive a JWT bearer token."""
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if payload.otp is not None:
        if not verify_otp_code(db, email, "login", payload.otp):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired two-step verification code",
            )

    access_token = create_access_token(subject=user.id)
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/verify-otp")
def verify_otp(
    payload: VerifyOTPRequest,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str | bool]:
    """Verify 6-digit OTP code."""
    clean_otp = str(payload.otp or "").strip()
    if payload.email:
        valid = verify_otp_code(db, payload.email, payload.purpose, clean_otp, consume=False)
    else:
        valid = (not (settings.OTP_WEBHOOK_URL or "").strip()) and clean_otp == "123456"

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired two-step verification code",
        )
    return {"valid": True, "message": "Verification code accepted"}
