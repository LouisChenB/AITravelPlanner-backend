from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class APIModel(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class MessageResponse(APIModel):
    message: str


class IdResponse(APIModel):
    id: str


class TimestampedModel(APIModel):
    id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PermissionLevel(StrEnum):
    view = "view"
    comment = "comment"
    expense = "expense"
    edit = "edit"
    admin = "admin"


class ExportType(StrEnum):
    text = "text"
    markdown = "markdown"
    pdf = "pdf"
    image_card = "image_card"
    calendar = "calendar"
    xiaohongshu = "xiaohongshu"


class GenericTask(APIModel):
    id: str
    status: str
    result: dict[str, Any] | None = None
    error: str | None = None


class GeoPoint(APIModel):
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
