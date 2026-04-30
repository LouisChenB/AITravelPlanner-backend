from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import Field

from app.schemas.common import APIModel
from app.schemas.itinerary import PlaceCandidate
from app.schemas.trips import Trip


class TravelRequirementInput(APIModel):
    text: str = Field(min_length=1)
    context: dict[str, Any] = {}


class ParsedTravelRequirement(APIModel):
    destination: str | None = None
    departure_city: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    days: int | None = Field(default=None, ge=1)
    traveler_count: int | None = Field(default=None, ge=1)
    population: list[str] = []
    budget_total: float | None = Field(default=None, ge=0)
    preferences: list[str] = []
    restrictions: list[str] = []
    must_go: list[str] = []
    avoid: list[str] = []
    accommodation_preference: str | None = None
    food_preference: str | None = None
    transport_preference: str | None = None
    pace: str | None = None
    missing_fields: list[str] = []


class GenerateItineraryRequest(APIModel):
    destination: str = Field(max_length=80)
    departure_city: str | None = None
    start_date: date
    end_date: date
    traveler_count: int = Field(default=1, ge=1, le=50)
    budget_total: float | None = Field(default=None, ge=0)
    preferences: list[str] = []
    restrictions: list[str] = []
    must_go: list[str] = []
    avoid: list[str] = []
    style_tags: list[str] = []
    pace: str | None = None
    accommodation_preference: str | None = None
    food_preference: str | None = None
    transport_preference: str | None = None
    imported_content_ids: list[str] = []
    save: bool = True


class GeneratedItineraryResponse(APIModel):
    trip: Trip
    itinerary: dict
    budget: dict
    assumptions: list[str]
    alternatives: dict[str, Any]


class AgentChatRequest(APIModel):
    trip_id: str | None = None
    message: str = Field(min_length=1)
    conversation_id: str | None = None
    short_term_memory: list[dict[str, Any]] = []


class AgentChatResponse(APIModel):
    conversation_id: str
    answer: str
    tool_calls: list[dict[str, Any]] = []
    suggested_actions: list[str] = []
    updated_requirement: ParsedTravelRequirement | None = None


class DynamicAdjustRequest(APIModel):
    trip_id: str
    current_location: str | None = None
    state: str | None = Field(default=None, examples=["有点累", "今天下雨", "预算超了"])
    instruction: str | None = None


class DynamicAdjustResponse(APIModel):
    summary: str
    place_candidates: list[PlaceCandidate] = []
    schedule_changes: list[dict[str, Any]] = []
    reminders: list[str] = []


class BudgetGuardianRequest(APIModel):
    trip_id: str
    hard_limit: float | None = Field(default=None, ge=0)
    mode: str = Field(default="normal", pattern="^(normal|strict)$")
