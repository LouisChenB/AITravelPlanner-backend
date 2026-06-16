from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import Field

from app.schemas.common import APIModel, TimestampedModel
from app.schemas.itinerary import PlaceCandidate


class ImportPlatform(StrEnum):
    xiaohongshu = "xiaohongshu"
    douyin = "douyin"
    bilibili = "bilibili"
    manual = "manual"
    other = "other"


class ImportTextRequest(APIModel):
    platform: ImportPlatform = ImportPlatform.xiaohongshu
    raw_text: str = Field(min_length=1)
    source_url: str | None = None
    user_instruction: str | None = None


class ImportUrlRequest(APIModel):
    platform: ImportPlatform = ImportPlatform.xiaohongshu
    source_url: str
    raw_text: str | None = Field(
        default=None, description="链接受平台限制时，前端可同时传入用户复制出的正文"
    )
    user_instruction: str | None = None


class ImportedContent(TimestampedModel):
    trip_id: str
    platform: ImportPlatform
    source_url: str | None = None
    raw_text: str | None = None
    extracted_places: list[dict[str, Any]] = Field(default_factory=list)
    extracted_tips: list[str] = Field(default_factory=list)
    credibility_notes: list[str] = Field(default_factory=list)
    is_persisted: bool = True


class ImportParseResponse(APIModel):
    imported_content: ImportedContent
    places: list[PlaceCandidate]
    tips: list[str]
    credibility_notes: list[str]


class MergeImportedContentRequest(APIModel):
    target_day_id: str | None = None
    selected_place_names: list[str] | None = None
    mode: str = Field(default="append", pattern="^(append|replace|replan)$")
    instruction: str | None = None


class MergeImportedContentPreviewRequest(MergeImportedContentRequest):
    places: list[PlaceCandidate] = Field(default_factory=list)
