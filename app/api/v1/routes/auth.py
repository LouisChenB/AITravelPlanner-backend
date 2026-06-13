from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser
from app.dependencies import bearer_scheme, get_current_user
from app.infrastructure.database import get_database
from app.schemas.auth import AuthTokenResponse, UsernameLoginRequest
from app.services.auth import AuthService

router = APIRouter()


@router.post("/login", response_model=AuthTokenResponse)
async def login(
    payload: UsernameLoginRequest,
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    if settings.disable_auth:
        return AuthTokenResponse(
            access_token="dev-token",
            refresh_token=None,
            expires_in=settings.auth_token_ttl_seconds,
            token_type="bearer",
            user={
                "id": "00000000-0000-0000-0000-000000000001",
                "username": payload.username or "dev",
                "nickname": "本地体验用户",
                "role": "authenticated",
                "metadata": {"auth_disabled": True},
            },
        )
    db = get_database(settings)
    return await AuthService(db, settings).login_username(payload)


@router.post("/logout")
async def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> dict:
    if settings.disable_auth:
        return {"message": "已退出登录"}
    if not credentials or not credentials.credentials:
        return {"message": "已退出登录"}
    db = get_database(settings)
    return await AuthService(db, settings).logout(credentials.credentials)


@router.get("/me", response_model=CurrentUser)
async def me(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    return user
