from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field

from app.schemas.common import APIModel, TimestampedModel
from app.schemas.trips import Trip


class UserProfileBase(APIModel):
    nickname: str | None = Field(default=None, max_length=40)
    avatar_url: str | None = None
    gender: str | None = Field(default=None, max_length=20)
    age_range: str | None = Field(default=None, max_length=30)
    home_city: str | None = None
    default_departure_city: str | None = None
    preferences: list[str] = []
    dietary_restrictions: list[str] = []
    budget_habit: str | None = None


class UserProfileUpdate(UserProfileBase):
    pass


class UserProfile(TimestampedModel, UserProfileBase):
    pass


class TravelCompanionCreate(APIModel):
    name: str = Field(max_length=60)
    relation: str | None = Field(default=None, max_length=40)
    preferences: list[str] = []
    restrictions: list[str] = []
    notes: str | None = None


class TravelCompanionUpdate(APIModel):
    name: str | None = Field(default=None, max_length=60)
    relation: str | None = Field(default=None, max_length=40)
    preferences: list[str] | None = None
    restrictions: list[str] | None = None
    notes: str | None = None


class TravelCompanion(TimestampedModel, TravelCompanionCreate):
    user_id: str


class AgentMemoryCreate(APIModel):
    memory_type: str
    content: dict[str, Any]
    confidence: float = Field(default=0.7, ge=0, le=1)
    source: str = "user"


class AgentMemoryUpdate(APIModel):
    memory_type: str | None = None
    content: dict[str, Any] | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    source: str | None = None


class AgentMemory(TimestampedModel, AgentMemoryCreate):
    user_id: str
    updated_at: datetime | None = None


class UserBootstrapResponse(APIModel):
    profile: UserProfile
    memories: list[AgentMemory]
    trips: list[Trip]
