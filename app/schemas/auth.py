from __future__ import annotations

from pydantic import EmailStr, Field

from app.schemas.common import APIModel


class EmailSignUpRequest(APIModel):
    email: EmailStr
    password: str = Field(min_length=8)
    nickname: str | None = Field(default=None, max_length=40)


class EmailLoginRequest(APIModel):
    email: EmailStr
    password: str = Field(min_length=8)


class PhoneOtpRequest(APIModel):
    phone: str = Field(min_length=6, max_length=32)


class PhoneVerifyRequest(APIModel):
    phone: str = Field(min_length=6, max_length=32)
    token: str = Field(min_length=4, max_length=12)


class AuthTokenResponse(APIModel):
    access_token: str
    refresh_token: str | None = None
    expires_in: int | None = None
    token_type: str = "bearer"
    user: dict
