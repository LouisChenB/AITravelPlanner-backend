from __future__ import annotations

from collections.abc import AsyncGenerator

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.exceptions import UnauthorizedError
from app.core.security import CurrentUser
from app.infrastructure.database import Database, get_database
from app.services.auth import AuthService

bearer_scheme = HTTPBearer(auto_error=False)


async def get_db(settings: Settings = Depends(get_settings)) -> AsyncGenerator[Database, None]:
    database = get_database(settings)
    yield database


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    if not credentials or not credentials.credentials:
        if settings.dev_auth_enabled:
            return await AuthService(db, settings).development_user()
        raise UnauthorizedError()
    auth_service = AuthService(db, settings)
    try:
        return await auth_service.current_user_from_token(credentials.credentials)
    except UnauthorizedError:
        if settings.dev_auth_enabled:
            return await auth_service.development_user()
        raise
