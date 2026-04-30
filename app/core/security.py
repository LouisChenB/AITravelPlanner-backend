from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr


class CurrentUser(BaseModel):
    id: str
    email: EmailStr | None = None
    phone: str | None = None
    role: str = "authenticated"
    access_token: str | None = None
    metadata: dict = {}

    model_config = ConfigDict(extra="allow")
