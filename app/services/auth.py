from __future__ import annotations

import asyncio
import hashlib
import logging
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from time import monotonic

from app.core.config import Settings
from app.core.exceptions import UnauthorizedError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.auth import AuthTokenResponse, UsernameLoginRequest

PASSWORD_HASH_SCHEME = "pbkdf2_sha256"
PASSWORD_HASH_ITERATIONS = 260_000

audit_logger = logging.getLogger("audit.auth")


@dataclass(slots=True)
class _AuthLookupResult:
    user: CurrentUser
    session_expires_at: datetime


@dataclass(slots=True)
class _CachedCurrentUser:
    user: CurrentUser
    expires_at: float


_auth_user_cache: dict[str, _CachedCurrentUser] = {}
_auth_user_lookup_tasks: dict[str, asyncio.Task[_AuthLookupResult]] = {}
_auth_user_cache_versions: dict[str, int] = {}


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
            audit_logger.warning(
                "Login failed",
                extra={"event": "auth.login_failed", "username": payload.username},
            )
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
        audit_logger.info(
            "Login succeeded",
            extra={
                "event": "auth.login_succeeded",
                "user_id": str(auth_user["id"]),
                "username": str(auth_user.get("username") or ""),
            },
        )
        return self._token_response(auth_user, token)

    async def logout(self, access_token: str) -> dict:
        token_hash = _hash_token(access_token)
        _invalidate_cached_current_user(token_hash)
        session = await self.db.get("auth_sessions", {"token_hash": token_hash})
        await self.db.update(
            "auth_sessions",
            {"token_hash": token_hash},
            {"revoked_at": _isoformat(_utc_now())},
        )
        _invalidate_cached_current_user(token_hash)
        audit_logger.info(
            "Logout requested",
            extra={
                "event": "auth.logout",
                "user_id": str(session.get("user_id")) if session else None,
                "session_found": bool(session),
            },
        )
        return {"message": "已退出登录"}

    async def current_user_from_token(self, access_token: str) -> CurrentUser:
        token_hash = _hash_token(access_token)
        cached = _get_cached_current_user(token_hash)
        if cached:
            return cached

        cache_version = _auth_user_cache_versions.get(token_hash, 0)
        task = _auth_user_lookup_tasks.get(token_hash)
        if task is None:
            task = asyncio.create_task(self._lookup_current_user(token_hash, access_token))
            _auth_user_lookup_tasks[token_hash] = task
        try:
            result = await task
        finally:
            if _auth_user_lookup_tasks.get(token_hash) is task:
                _auth_user_lookup_tasks.pop(token_hash, None)

        ttl_seconds = _auth_user_cache_ttl(self.settings, result.session_expires_at)
        if ttl_seconds > 0 and _auth_user_cache_versions.get(token_hash, 0) == cache_version:
            _auth_user_cache[token_hash] = _CachedCurrentUser(
                user=result.user.model_copy(deep=True),
                expires_at=monotonic() + ttl_seconds,
            )
        return result.user.model_copy(deep=True)

    async def _lookup_current_user(self, token_hash: str, access_token: str) -> _AuthLookupResult:
        session = await self.db.get("auth_sessions", {"token_hash": token_hash})
        if not session:
            audit_logger.warning("Token authentication failed", extra={"event": "auth.token_invalid"})
            raise UnauthorizedError()
        if session.get("revoked_at"):
            audit_logger.warning(
                "Revoked token rejected",
                extra={"event": "auth.token_revoked", "user_id": str(session.get("user_id") or "")},
            )
            raise UnauthorizedError()
        if _is_expired(str(session.get("expires_at") or "")):
            audit_logger.warning(
                "Expired token rejected",
                extra={"event": "auth.token_expired", "user_id": str(session.get("user_id") or "")},
            )
            raise UnauthorizedError()
        auth_user = await self.db.get("auth_users", {"id": session.get("user_id")})
        if not auth_user or auth_user.get("disabled"):
            audit_logger.warning(
                "Token user rejected",
                extra={"event": "auth.user_rejected", "user_id": str(session.get("user_id") or "")},
            )
            raise UnauthorizedError()
        return _AuthLookupResult(
            user=self._current_user(auth_user, access_token),
            session_expires_at=_parse_utc_datetime(str(session.get("expires_at") or "")) or _utc_now(),
        )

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
    expires_at = _parse_utc_datetime(value)
    if expires_at is None:
        return True
    return expires_at <= _utc_now()


def _parse_utc_datetime(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _get_cached_current_user(token_hash: str) -> CurrentUser | None:
    cached = _auth_user_cache.get(token_hash)
    if not cached:
        return None
    if cached.expires_at <= monotonic():
        _auth_user_cache.pop(token_hash, None)
        return None
    return cached.user.model_copy(deep=True)


def _invalidate_cached_current_user(token_hash: str) -> None:
    _auth_user_cache.pop(token_hash, None)
    _auth_user_lookup_tasks.pop(token_hash, None)
    _auth_user_cache_versions[token_hash] = _auth_user_cache_versions.get(token_hash, 0) + 1


def _auth_user_cache_ttl(settings: Settings, session_expires_at: datetime) -> float:
    configured_ttl = float(getattr(settings, "auth_user_cache_ttl_seconds", 0) or 0)
    if configured_ttl <= 0:
        return 0
    session_remaining = max(0.0, (session_expires_at - _utc_now()).total_seconds())
    return min(configured_ttl, session_remaining)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _isoformat(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
