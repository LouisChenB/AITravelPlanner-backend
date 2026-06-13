from __future__ import annotations

from collections.abc import AsyncGenerator

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.exceptions import UnauthorizedError
from app.core.logging import bind_user_context
from app.core.security import CurrentUser
from app.infrastructure.database import Database, get_database
from app.services.auth import AuthService

bearer_scheme = HTTPBearer(auto_error=False)


async def get_db(settings: Settings = Depends(get_settings)) -> AsyncGenerator[Database, None]:
    database = get_database(settings)
    yield database


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    if settings.disable_auth:
        user = CurrentUser(
            id="00000000-0000-0000-0000-000000000001",
            username="dev",
            nickname="本地体验用户",
            role="authenticated",
            access_token="dev-token",
            metadata={"auth_disabled": True},
        )
        bind_user_context(user.id)
        return user
    if not credentials or not credentials.credentials:
        raise UnauthorizedError()
    db = get_database(settings)
    user = await AuthService(db, settings).current_user_from_token(credentials.credentials)
    bind_user_context(user.id)
    return user
