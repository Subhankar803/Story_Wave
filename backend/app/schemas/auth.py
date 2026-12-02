"""Register/login/token/OTP schemas."""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr


class UserRegister(BaseModel):
    email: EmailStr
    password: str
    otp: str | None = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str
    otp: str | None = None


class SendOTPRequest(BaseModel):
    email: EmailStr
    purpose: Literal["login", "register"] = "login"
    name: str | None = None
    password: str | None = None


class SendOTPResponse(BaseModel):
    sent: bool = True
    delivery: str
    message: str
    expires_in_minutes: int = 10


class VerifyOTPRequest(BaseModel):
    otp: str
    email: EmailStr | None = None
    purpose: Literal["login", "register"] = "login"


class UserOut(BaseModel):
    id: int
    email: EmailStr
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: str | None = None
    exp: int | None = None
