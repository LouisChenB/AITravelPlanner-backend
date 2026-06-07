from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.auth import AuthTokenResponse, UsernameLoginRequest

PASSWORD_HASH_SCHEME = "pbkdf2_sha256"
PASSWORD_HASH_ITERATIONS = 260_000


class AuthService:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    async def login_username(self, payload: UsernameLoginRequest) -> AuthTokenResponse:
        auth_user = await self.db.get("auth_users", {"username": payload.username})
        if not auth_user or auth_user.get("disabled") or not verify_password(
            payload.password,
            str(auth_user.get("password_hash") or ""),
        ):
            raise UnauthorizedError("用户名或密码错误")

        token = secrets.token_urlsafe(32)
        expires_at = _utc_now() + timedelta(seconds=self.settings.auth_token_ttl_seconds)
        await self.db.insert(
            "auth_sessions",
            {
                "user_id": auth_user["id"],
                "token_hash": _hash_token(token),
                "expires_at": _isoformat(expires_at),
            },
        )
        await self.db.update("auth_users", {"id": auth_user["id"]}, {"last_login_at": _isoformat(_utc_now())})
        return self._token_response(auth_user, token)

    async def logout(self, access_token: str) -> dict:
        await self.db.update(
            "auth_sessions",
            {"token_hash": _hash_token(access_token)},
            {"revoked_at": _isoformat(_utc_now())},
        )
        return {"message": "已退出登录"}

    async def current_user_from_token(self, access_token: str) -> CurrentUser:
        session = await self.db.get("auth_sessions", {"token_hash": _hash_token(access_token)})
        if not session or session.get("revoked_at") or _is_expired(str(session.get("expires_at") or "")):
            raise UnauthorizedError()
        auth_user = await self.db.get("auth_users", {"id": session.get("user_id")})
        if not auth_user or auth_user.get("disabled"):
            raise UnauthorizedError()
        return self._current_user(auth_user, access_token)

    def _current_user(self, auth_user: dict, access_token: str | None) -> CurrentUser:
        username = str(auth_user.get("username") or "")
        nickname = auth_user.get("nickname") or username
        return CurrentUser(
            id=str(auth_user["id"]),
            username=username,
            nickname=nickname,
            role="authenticated",
            access_token=access_token,
            metadata={"username": username, "nickname": nickname},
        )

    def _token_response(self, auth_user: dict, access_token: str) -> AuthTokenResponse:
        username = str(auth_user.get("username") or "")
        nickname = auth_user.get("nickname") or username
        user = {
            "id": str(auth_user["id"]),
            "username": username,
            "nickname": nickname,
            "avatar_url": auth_user.get("avatar_url"),
        }
        return AuthTokenResponse(
            access_token=access_token,
            refresh_token=None,
            expires_in=self.settings.auth_token_ttl_seconds,
            token_type="bearer",
            user=user,
        )


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PASSWORD_HASH_ITERATIONS,
    ).hex()
    return f"{PASSWORD_HASH_SCHEME}${PASSWORD_HASH_ITERATIONS}${salt}${digest}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        scheme, iterations_text, salt, expected = password_hash.split("$", 3)
        iterations = int(iterations_text)
    except ValueError:
        return False
    if scheme != PASSWORD_HASH_SCHEME or iterations <= 0:
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return secrets.compare_digest(actual, expected)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _is_expired(value: str) -> bool:
    try:
        expires_at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return True
    return expires_at <= _utc_now()


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _isoformat(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
