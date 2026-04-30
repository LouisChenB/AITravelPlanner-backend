from __future__ import annotations

import datetime as dt
from enum import StrEnum

from pydantic import Field

from app.schemas.common import APIModel, GeoPoint, TimestampedModel


class ItineraryItemType(StrEnum):
    attraction = "attraction"
    restaurant = "restaurant"
    hotel = "hotel"
    shopping = "shopping"
    transport = "transport"
    photo_spot = "photo_spot"
    rest = "rest"
    activity = "activity"
    other = "other"


class ItineraryDayCreate(APIModel):
    date: dt.date
    day_index: int = Field(ge=1)
    summary: str | None = None
    estimated_cost: float | None = Field(default=None, ge=0)
    estimated_distance: float | None = Field(default=None, ge=0)
    notes: str | None = None


class ItineraryDayUpdate(APIModel):
    date: dt.date | None = None
    day_index: int | None = Field(default=None, ge=1)
    summary: str | None = None
    estimated_cost: float | None = Field(default=None, ge=0)
    estimated_distance: float | None = Field(default=None, ge=0)
    notes: str | None = None


class ItineraryDay(TimestampedModel, ItineraryDayCreate):
    trip_id: str


class ItineraryItemCreate(APIModel):
    title: str = Field(max_length=120)
    type: ItineraryItemType = ItineraryItemType.other
    address: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    start_time: dt.time | None = None
    end_time: dt.time | None = None
    estimated_duration: int | None = Field(default=None, ge=0, description="分钟")
    estimated_cost: float | None = Field(default=None, ge=0)
    transport_to_next: dict | None = None
    source: str = "manual"
    notes: str | None = None
    tags: list[str] = []
    sort_order: int = 0


class ItineraryItemUpdate(APIModel):
    title: str | None = Field(default=None, max_length=120)
    type: ItineraryItemType | None = None
    address: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    start_time: dt.time | None = None
    end_time: dt.time | None = None
    estimated_duration: int | None = Field(default=None, ge=0)
    estimated_cost: float | None = Field(default=None, ge=0)
    transport_to_next: dict | None = None
    source: str | None = None
    notes: str | None = None
    tags: list[str] | None = None
    sort_order: int | None = None


class ItineraryItem(TimestampedModel, ItineraryItemCreate):
    trip_id: str
    day_id: str


class ItineraryDayWithItems(ItineraryDay):
    items: list[ItineraryItem] = []


class ItineraryResponse(APIModel):
    trip_id: str
    days: list[ItineraryDayWithItems]


class ItineraryReorderRequest(APIModel):
    day_id: str
    item_ids: list[str] = Field(min_length=1)


class PlaceCandidate(APIModel):
    name: str
    type: ItineraryItemType = ItineraryItemType.other
    address: str | None = None
    location: GeoPoint | None = None
    tags: list[str] = []
    estimated_cost: float | None = None
    notes: str | None = None
