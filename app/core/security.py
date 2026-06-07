from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class CurrentUser(BaseModel):
    id: str
    username: str | None = None
    nickname: str | None = None
    role: str = "authenticated"
    access_token: str | None = None
    metadata: dict = {}

    model_config = ConfigDict(extra="allow")
