from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser
from app.dependencies import bearer_scheme, get_current_user, get_db
from app.infrastructure.database import Database
from app.schemas.auth import AuthTokenResponse, UsernameLoginRequest
from app.services.auth import AuthService

router = APIRouter()


@router.post("/login", response_model=AuthTokenResponse)
async def login(
    payload: UsernameLoginRequest,
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    return await AuthService(db, settings).login_username(payload)


@router.post("/logout")
async def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    if not credentials or not credentials.credentials:
        return {"message": "已退出登录"}
    return await AuthService(db, settings).logout(credentials.credentials)


@router.get("/me", response_model=CurrentUser)
async def me(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    return user
