from __future__ import annotations

from datetime import date
from enum import StrEnum

from pydantic import Field

from app.schemas.collaboration import TripCollaborator
from app.schemas.common import APIModel, TimestampedModel
from app.schemas.expenses import BudgetAnalysisResponse, Expense
from app.schemas.imports import ImportedContent
from app.schemas.itinerary import ItineraryResponse


class TripStatus(StrEnum):
    draft = "draft"
    planning = "planning"
    active = "active"
    completed = "completed"
    archived = "archived"


class TripBase(APIModel):
    title: str = Field(max_length=120)
    destination: str = Field(max_length=80)
    departure_city: str | None = Field(default=None, max_length=80)
    start_date: date
    end_date: date
    traveler_count: int = Field(default=1, ge=1, le=50)
    budget_total: float | None = Field(default=None, ge=0)
    status: TripStatus = TripStatus.draft
    style_tags: list[str] = []
    pace: str | None = Field(default=None, max_length=40)


class TripCreate(TripBase):
    pass


class TripUpdate(APIModel):
    title: str | None = Field(default=None, max_length=120)
    destination: str | None = Field(default=None, max_length=80)
    departure_city: str | None = Field(default=None, max_length=80)
    start_date: date | None = None
    end_date: date | None = None
    traveler_count: int | None = Field(default=None, ge=1, le=50)
    budget_total: float | None = Field(default=None, ge=0)
    status: TripStatus | None = None
    style_tags: list[str] | None = None
    pace: str | None = Field(default=None, max_length=40)


class Trip(TimestampedModel, TripBase):
    owner_id: str


class TripVersion(TimestampedModel):
    trip_id: str
    version_number: int
    title: str
    reason: str | None = None
    snapshot: dict


class VersionCompareResponse(APIModel):
    from_version: int
    to_version: int
    cost_delta: float
    place_count_delta: int
    distance_delta: float
    summary: list[str]


class TripWorkspaceResponse(APIModel):
    trip: Trip
    itinerary: ItineraryResponse
    expenses: list[Expense]
    budget: BudgetAnalysisResponse
    imports: list[ImportedContent]
    collaborators: list[TripCollaborator]
