from __future__ import annotations

from uuid import NAMESPACE_URL, uuid5

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError, UnauthorizedError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.auth import (
    AuthTokenResponse,
    EmailLoginRequest,
    EmailSignUpRequest,
    PhoneOtpRequest,
    PhoneVerifyRequest,
)


class AuthService:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings

    async def signup_email(self, payload: EmailSignUpRequest) -> AuthTokenResponse:
        if not self.settings.supabase_configured and self.settings.dev_auth_enabled:
            return self._dev_token(str(payload.email), {"nickname": payload.nickname})
        data = await self._auth_request(
            "POST",
            "/signup",
            json={
                "email": str(payload.email),
                "password": payload.password,
                "data": {"nickname": payload.nickname} if payload.nickname else {},
            },
        )
        return self._token_response(data)

    async def login_email(self, payload: EmailLoginRequest) -> AuthTokenResponse:
        if not self.settings.supabase_configured and self.settings.dev_auth_enabled:
            return self._dev_token(str(payload.email), {})
        data = await self._auth_request(
            "POST",
            "/token",
            params={"grant_type": "password"},
            json={"email": str(payload.email), "password": payload.password},
        )
        return self._token_response(data)

    async def send_phone_otp(self, payload: PhoneOtpRequest) -> dict:
        if not self.settings.supabase_configured and self.settings.dev_auth_enabled:
            return {"message": "开发模式下任意验证码均可通过", "phone": payload.phone}
        return await self._auth_request("POST", "/otp", json={"phone": payload.phone})

    async def verify_phone_otp(self, payload: PhoneVerifyRequest) -> AuthTokenResponse:
        if not self.settings.supabase_configured and self.settings.dev_auth_enabled:
            return self._dev_token(payload.phone, {"phone": payload.phone})
        data = await self._auth_request(
            "POST",
            "/verify",
            json={"phone": payload.phone, "token": payload.token, "type": "sms"},
        )
        return self._token_response(data)

    async def logout(self, access_token: str) -> dict:
        if access_token.startswith("dev:"):
            return {"message": "已退出开发模式会话"}
        await self._auth_request("POST", "/logout", access_token=access_token)
        return {"message": "已退出登录"}

    async def current_user_from_token(self, access_token: str) -> CurrentUser:
        if self.settings.dev_auth_enabled and access_token.startswith("dev:"):
            subject = access_token.removeprefix("dev:")
            user_id = str(uuid5(NAMESPACE_URL, subject))
            email = subject if "@" in subject else None
            phone = subject if "@" not in subject else None
            return CurrentUser(id=user_id, email=email, phone=phone, access_token=access_token)

        if not self.settings.supabase_configured:
            raise UnauthorizedError("Supabase 未配置，且开发鉴权未启用")

        data = await self._auth_request("GET", "/user", access_token=access_token)
        user = data.get("user", data)
        return CurrentUser(
            id=user["id"],
            email=user.get("email"),
            phone=user.get("phone"),
            role=user.get("role", "authenticated"),
            access_token=access_token,
            metadata=user.get("user_metadata") or {},
        )

    async def _auth_request(
        self,
        method: str,
        path: str,
        *,
        json: dict | None = None,
        params: dict | None = None,
        access_token: str | None = None,
    ) -> dict:
        if not self.settings.supabase_url:
            raise ExternalServiceError("Supabase Auth", "SUPABASE_URL 未配置")
        headers = {
            "apikey": self.settings.supabase_anon_key or "",
            "Content-Type": "application/json",
        }
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        url = f"{self.settings.supabase_url.rstrip()}/auth/v1{path}"
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.request(method, url, json=json, params=params, headers=headers)
        if response.status_code >= 400:
            raise ExternalServiceError("Supabase Auth", response.text, {"status_code": response.status_code})
        return response.json() if response.content else {}

    def _token_response(self, data: dict) -> AuthTokenResponse:
        return AuthTokenResponse(
            access_token=data.get("access_token") or data.get("session", {}).get("access_token", ""),
            refresh_token=data.get("refresh_token") or data.get("session", {}).get("refresh_token"),
            expires_in=data.get("expires_in") or data.get("session", {}).get("expires_in"),
            token_type=data.get("token_type", "bearer"),
            user=data.get("user", {}),
        )

    def _dev_token(self, subject: str, metadata: dict) -> AuthTokenResponse:
        user_id = str(uuid5(NAMESPACE_URL, subject))
        return AuthTokenResponse(
            access_token=f"dev:{subject}",
            refresh_token=None,
            expires_in=86400,
            token_type="bearer",
            user={"id": user_id, "email": subject if "@" in subject else None, **metadata},
        )
