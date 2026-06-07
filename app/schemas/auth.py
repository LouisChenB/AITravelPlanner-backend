from __future__ import annotations

from pydantic import Field

from app.schemas.common import APIModel


class UsernameLoginRequest(APIModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1)


class AuthTokenResponse(APIModel):
    access_token: str
    refresh_token: str | None = None
    expires_in: int | None = None
    token_type: str = "bearer"
    user: dict
