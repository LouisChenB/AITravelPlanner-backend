from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.security import CurrentUser
from app.dependencies import get_current_user, get_db
from app.infrastructure.database import Database
from app.schemas.itinerary import (
    ItineraryDay,
    ItineraryDayCreate,
    ItineraryDayUpdate,
    ItineraryItem,
    ItineraryItemCreate,
    ItineraryItemUpdate,
    ItineraryReorderRequest,
    ItineraryResponse,
)
from app.services.itinerary import ItineraryService

router = APIRouter()


@router.get("/trips/{trip_id}/itinerary", response_model=ItineraryResponse)
async def get_itinerary(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ItineraryResponse:
    return await ItineraryService(db).get_itinerary(user, trip_id)


@router.post("/trips/{trip_id}/itinerary/days", response_model=ItineraryDay)
async def create_day(
    trip_id: str,
    payload: ItineraryDayCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ItineraryDay:
    return await ItineraryService(db).create_day(user, trip_id, payload)


@router.patch("/itinerary/days/{day_id}", response_model=ItineraryDay)
async def update_day(
    day_id: str,
    payload: ItineraryDayUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ItineraryDay:
    return await ItineraryService(db).update_day(user, day_id, payload)


@router.delete("/itinerary/days/{day_id}")
async def delete_day(
    day_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> dict:
    return await ItineraryService(db).delete_day(user, day_id)


@router.post("/itinerary/days/{day_id}/items", response_model=ItineraryItem)
async def create_item(
    day_id: str,
    payload: ItineraryItemCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ItineraryItem:
    return await ItineraryService(db).create_item(user, day_id, payload)


@router.patch("/itinerary/items/{item_id}", response_model=ItineraryItem)
async def update_item(
    item_id: str,
    payload: ItineraryItemUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ItineraryItem:
    return await ItineraryService(db).update_item(user, item_id, payload)


@router.delete("/itinerary/items/{item_id}")
async def delete_item(
    item_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> dict:
    return await ItineraryService(db).delete_item(user, item_id)


@router.post("/trips/{trip_id}/itinerary/reorder", response_model=ItineraryResponse)
async def reorder_items(
    trip_id: str,
    payload: ItineraryReorderRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ItineraryResponse:
    return await ItineraryService(db).reorder_items(user, trip_id, payload)
