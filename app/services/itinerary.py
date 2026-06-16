from __future__ import annotations

from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.common import PermissionLevel
from app.schemas.itinerary import (
    ItineraryDay,
    ItineraryDayCreate,
    ItineraryDayUpdate,
    ItineraryDayWithItems,
    ItineraryItem,
    ItineraryItemCreate,
    ItineraryItemUpdate,
    ItineraryReorderRequest,
    ItineraryResponse,
)
from app.services.trips import TripService


class ItineraryService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.trips = TripService(db)

    async def get_itinerary(self, user: CurrentUser, trip_id: str) -> ItineraryResponse:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        return await self.get_trip_itinerary(trip_id)

    async def get_trip_itinerary(self, trip_id: str) -> ItineraryResponse:
        # Callers must perform trip permission checks before using this helper.
        days = await self.db.select("itinerary_days", {"trip_id": trip_id}, order_by="day_index.asc")
        items = await self.db.select("itinerary_items", {"trip_id": trip_id}, order_by="sort_order.asc")
        items_by_day: dict[str, list[ItineraryItem]] = {}
        for row in items:
            items_by_day.setdefault(row["day_id"], []).append(ItineraryItem(**row))
        result = [
            ItineraryDayWithItems(**day, items=items_by_day.get(day["id"], []))
            for day in days
        ]
        return ItineraryResponse(trip_id=trip_id, days=result)

    async def create_day(
        self,
        user: CurrentUser,
        trip_id: str,
        payload: ItineraryDayCreate,
        *,
        save_version: bool = True,
    ) -> ItineraryDay:
        await self.trips.get_trip(user, trip_id, PermissionLevel.edit)
        row = await self.db.insert(
            "itinerary_days",
            {"trip_id": trip_id, **payload.model_dump(mode="json")},
        )
        if save_version:
            await self.trips.save_version(user, trip_id, "新增每日行程")
        return ItineraryDay(**row)

    async def update_day(self, user: CurrentUser, day_id: str, payload: ItineraryDayUpdate) -> ItineraryDay:
        day = await self._get_day(day_id)
        await self.trips.get_trip(user, day["trip_id"], PermissionLevel.edit)
        rows = await self.db.update(
            "itinerary_days",
            {"id": day_id},
            payload.model_dump(mode="json", exclude_unset=True),
        )
        await self.trips.save_version(user, day["trip_id"], "更新每日行程")
        return ItineraryDay(**rows[0])

    async def delete_day(self, user: CurrentUser, day_id: str) -> dict:
        day = await self._get_day(day_id)
        await self.trips.get_trip(user, day["trip_id"], PermissionLevel.edit)
        await self.db.delete("itinerary_items", {"day_id": day_id})
        await self.db.delete("itinerary_days", {"id": day_id})
        await self.trips.save_version(user, day["trip_id"], "删除每日行程")
        return {"message": "已删除每日行程"}

    async def create_item(
        self,
        user: CurrentUser,
        day_id: str,
        payload: ItineraryItemCreate,
        *,
        save_version: bool = True,
    ) -> ItineraryItem:
        day = await self._get_day(day_id)
        await self.trips.get_trip(user, day["trip_id"], PermissionLevel.edit)
        row = await self.db.insert(
            "itinerary_items",
            {"trip_id": day["trip_id"], "day_id": day_id, **payload.model_dump(mode="json")},
        )
        if save_version:
            await self.trips.save_version(user, day["trip_id"], "新增行程地点")
        return ItineraryItem(**row)

    async def update_item(self, user: CurrentUser, item_id: str, payload: ItineraryItemUpdate) -> ItineraryItem:
        item = await self._get_item(item_id)
        await self.trips.get_trip(user, item["trip_id"], PermissionLevel.edit)
        rows = await self.db.update(
            "itinerary_items",
            {"id": item_id},
            payload.model_dump(mode="json", exclude_unset=True),
        )
        await self.trips.save_version(user, item["trip_id"], "更新行程地点")
        return ItineraryItem(**rows[0])

    async def delete_item(self, user: CurrentUser, item_id: str) -> dict:
        item = await self._get_item(item_id)
        await self.trips.get_trip(user, item["trip_id"], PermissionLevel.edit)
        await self.db.delete("itinerary_items", {"id": item_id})
        await self.trips.save_version(user, item["trip_id"], "删除行程地点")
        return {"message": "已删除行程地点"}

    async def reorder_items(self, user: CurrentUser, trip_id: str, payload: ItineraryReorderRequest) -> ItineraryResponse:
        await self.trips.get_trip(user, trip_id, PermissionLevel.edit)
        for index, item_id in enumerate(payload.item_ids):
            await self.db.update(
                "itinerary_items",
                {"id": item_id, "day_id": payload.day_id, "trip_id": trip_id},
                {"sort_order": index},
            )
        await self.trips.save_version(user, trip_id, "调整行程顺序")
        return await self.get_trip_itinerary(trip_id)

    async def _get_day(self, day_id: str) -> dict:
        day = await self.db.get("itinerary_days", {"id": day_id})
        if not day:
            raise NotFoundError("每日行程")
        return day

    async def _get_item(self, item_id: str) -> dict:
        item = await self.db.get("itinerary_items", {"id": item_id})
        if not item:
            raise NotFoundError("行程项目")
        return item
