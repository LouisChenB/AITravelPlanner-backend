from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser
from app.dependencies import bearer_scheme, get_current_user, get_db
from app.infrastructure.database import Database
from app.schemas.auth import (
    AuthTokenResponse,
    EmailLoginRequest,
    EmailSignUpRequest,
    PhoneOtpRequest,
    PhoneVerifyRequest,
)
from app.services.auth import AuthService

router = APIRouter()


@router.post("/email/signup", response_model=AuthTokenResponse)
async def signup_email(
    payload: EmailSignUpRequest,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    return await AuthService(db, settings).signup_email(payload)


@router.post("/email/login", response_model=AuthTokenResponse)
async def login_email(
    payload: EmailLoginRequest,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    return await AuthService(db, settings).login_email(payload)


@router.post("/phone/send-otp")
async def send_phone_otp(
    payload: PhoneOtpRequest,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await AuthService(db, settings).send_phone_otp(payload)


@router.post("/phone/verify-otp", response_model=AuthTokenResponse)
async def verify_phone_otp(
    payload: PhoneVerifyRequest,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    return await AuthService(db, settings).verify_phone_otp(payload)


@router.post("/logout")
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await AuthService(db, settings).logout(credentials.credentials)


@router.get("/me", response_model=CurrentUser)
async def me(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    return user
