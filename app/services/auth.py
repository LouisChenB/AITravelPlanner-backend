from __future__ import annotations

from uuid import NAMESPACE_URL, uuid5

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.auth import AuthTokenResponse, UsernameLoginRequest


class AuthService:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    async def login_username(self, payload: UsernameLoginRequest) -> AuthTokenResponse:
        if payload.username != self.settings.auth_username or payload.password != self.settings.auth_password:
            raise UnauthorizedError("用户名或密码错误")
        return self._token_response(payload.username)

    async def development_user(self) -> CurrentUser:
        return self._current_user(self.settings.auth_username, None)

    async def logout(self, access_token: str) -> dict:
        if not access_token.startswith("local:"):
            raise UnauthorizedError()
        return {"message": "已退出登录"}

    async def current_user_from_token(self, access_token: str) -> CurrentUser:
        if not access_token.startswith("local:"):
            raise UnauthorizedError()
        username = access_token.removeprefix("local:")
        if username != self.settings.auth_username:
            raise UnauthorizedError()
        return self._current_user(username, access_token)

    def _current_user(self, username: str, access_token: str | None) -> CurrentUser:
        return CurrentUser(
            id=self._user_id(username),
            username=username,
            nickname=self.settings.auth_nickname,
            role="authenticated",
            access_token=access_token,
            metadata={"username": username, "nickname": self.settings.auth_nickname},
        )

    def _token_response(self, username: str) -> AuthTokenResponse:
        user = {
            "id": self._user_id(username),
            "username": username,
            "nickname": self.settings.auth_nickname,
        }
        return AuthTokenResponse(
            access_token=f"local:{username}",
            refresh_token=None,
            expires_in=86400,
            token_type="bearer",
            user=user,
        )

    @staticmethod
    def _user_id(username: str) -> str:
        return str(uuid5(NAMESPACE_URL, f"ai-travel-planner:{username}"))
