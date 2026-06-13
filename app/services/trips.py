from __future__ import annotations

import logging
from datetime import date
from typing import Any

from fastapi.encoders import jsonable_encoder

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.common import PermissionLevel
from app.schemas.trips import (
    Trip,
    TripCreate,
    TripStatus,
    TripUpdate,
    TripVersion,
    VersionCompareResponse,
)

PERMISSION_RANK = {
    PermissionLevel.view: 1,
    PermissionLevel.comment: 2,
    PermissionLevel.expense: 3,
    PermissionLevel.edit: 4,
    PermissionLevel.admin: 5,
}

audit_logger = logging.getLogger("audit.permission")


class TripService:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def create_trip(
        self,
        user: CurrentUser,
        payload: TripCreate,
        *,
        save_version: bool = True,
    ) -> Trip:
        self._validate_dates(payload.start_date, payload.end_date)
        row = await self.db.insert(
            "trips",
            {"owner_id": user.id, **payload.model_dump(mode="json")},
        )
        trip = Trip(**row)
        if save_version:
            await self.save_version(user, trip.id, "创建计划")
        return trip

    async def list_trips(
        self,
        user: CurrentUser,
        *,
        destination: str | None = None,
        status: TripStatus | None = None,
    ) -> list[Trip]:
        own_rows = await self.db.select("trips", {"owner_id": user.id}, order_by="updated_at.desc")
        collaborator_rows = await self.db.select("trip_collaborators", {"user_id": user.id})
        collaborator_trip_ids = [row["trip_id"] for row in collaborator_rows if row.get("trip_id")]
        shared_rows = (
            await self.db.select("trips", {"id": collaborator_trip_ids}, order_by="updated_at.desc")
            if collaborator_trip_ids
            else []
        )
        rows = {row["id"]: row for row in own_rows + shared_rows}.values()
        trips = [Trip(**row) for row in rows]
        if destination:
            trips = [trip for trip in trips if destination in trip.destination]
        if status:
            trips = [trip for trip in trips if trip.status == status]
        return sorted(trips, key=lambda trip: str(trip.updated_at or ""), reverse=True)

    async def get_trip(self, user: CurrentUser, trip_id: str, permission: PermissionLevel = PermissionLevel.view) -> Trip:
        row = await self.db.get("trips", {"id": trip_id})
        if not row:
            raise NotFoundError("旅行计划")
        trip = Trip(**row)
        await self.ensure_permission(user, trip, permission)
        return trip

    async def update_trip(self, user: CurrentUser, trip_id: str, payload: TripUpdate) -> Trip:
        current = await self.get_trip(user, trip_id, PermissionLevel.edit)
        data = payload.model_dump(mode="json", exclude_unset=True)
        start_date = date.fromisoformat(data["start_date"]) if "start_date" in data else current.start_date
        end_date = date.fromisoformat(data["end_date"]) if "end_date" in data else current.end_date
        self._validate_dates(start_date, end_date)
        rows = await self.db.update("trips", {"id": trip_id}, data)
        trip = Trip(**rows[0])
        await self.save_version(user, trip_id, "更新计划信息")
        return trip

    async def archive_trip(self, user: CurrentUser, trip_id: str) -> dict:
        await self.get_trip(user, trip_id, PermissionLevel.admin)
        await self.db.update("trips", {"id": trip_id}, {"status": TripStatus.archived.value})
        await self.save_version(user, trip_id, "归档计划")
        return {"message": "已归档旅行计划"}

    async def duplicate_trip(self, user: CurrentUser, trip_id: str) -> Trip:
        trip = await self.get_trip(user, trip_id, PermissionLevel.view)
        new_trip = await self.create_trip(
            user,
            TripCreate(
                title=f"{trip.title} 副本",
                destination=trip.destination,
                departure_city=trip.departure_city,
                start_date=trip.start_date,
                end_date=trip.end_date,
                traveler_count=trip.traveler_count,
                budget_total=trip.budget_total,
                status=TripStatus.draft,
                style_tags=trip.style_tags,
                pace=trip.pace,
            ),
        )
        days = await self.db.select("itinerary_days", {"trip_id": trip_id}, order_by="day_index.asc")
        day_id_map: dict[str, str] = {}
        for day in days:
            old_id = day["id"]
            day_payload = {key: value for key, value in day.items() if key not in {"id", "created_at", "updated_at"}}
            day_payload["trip_id"] = new_trip.id
            new_day = await self.db.insert("itinerary_days", jsonable_encoder(day_payload))
            day_id_map[old_id] = new_day["id"]
        items = await self.db.select("itinerary_items", {"trip_id": trip_id})
        for item in items:
            item_payload = {key: value for key, value in item.items() if key not in {"id", "created_at", "updated_at"}}
            item_payload["trip_id"] = new_trip.id
            item_payload["day_id"] = day_id_map.get(item["day_id"])
            await self.db.insert("itinerary_items", jsonable_encoder(item_payload))
        await self.save_version(user, new_trip.id, "复制历史计划")
        return new_trip

    async def save_version(self, user: CurrentUser, trip_id: str, reason: str | None = None) -> TripVersion:
        del user
        snapshot = await self._build_snapshot(trip_id)
        existing = await self.db.select("trip_versions", {"trip_id": trip_id})
        version_number = len(existing) + 1
        title = snapshot.get("trip", {}).get("title", f"版本 {version_number}")
        row = await self.db.insert(
            "trip_versions",
            {
                "trip_id": trip_id,
                "version_number": version_number,
                "title": title,
                "reason": reason,
                "snapshot": snapshot,
            },
        )
        return TripVersion(**row)

    async def list_versions(self, user: CurrentUser, trip_id: str) -> list[TripVersion]:
        await self.get_trip(user, trip_id, PermissionLevel.view)
        rows = await self.db.select("trip_versions", {"trip_id": trip_id}, order_by="version_number.desc")
        return [TripVersion(**row) for row in rows]

    async def compare_versions(
        self, user: CurrentUser, trip_id: str, from_version: int, to_version: int
    ) -> VersionCompareResponse:
        await self.get_trip(user, trip_id, PermissionLevel.view)
        versions = await self.db.select("trip_versions", {"trip_id": trip_id})
        version_map = {row["version_number"]: row for row in versions}
        if from_version not in version_map or to_version not in version_map:
            raise NotFoundError("计划版本")
        old_metrics = _snapshot_metrics(version_map[from_version]["snapshot"])
        new_metrics = _snapshot_metrics(version_map[to_version]["snapshot"])
        cost_delta = new_metrics["cost"] - old_metrics["cost"]
        place_delta = new_metrics["places"] - old_metrics["places"]
        distance_delta = new_metrics["distance"] - old_metrics["distance"]
        summary = [
            f"预计费用变化 {cost_delta:+.2f}",
            f"地点数量变化 {place_delta:+d}",
            f"预计距离变化 {distance_delta:+.1f} km",
        ]
        return VersionCompareResponse(
            from_version=from_version,
            to_version=to_version,
            cost_delta=cost_delta,
            place_count_delta=place_delta,
            distance_delta=distance_delta,
            summary=summary,
        )

    async def ensure_permission(
        self,
        user: CurrentUser,
        trip: Trip | str,
        permission: PermissionLevel = PermissionLevel.view,
    ) -> None:
        if isinstance(trip, str):
            trip = await self.get_trip(user, trip, PermissionLevel.view)
        if trip.owner_id == user.id:
            return
        collaborators = await self.db.select("trip_collaborators", {"trip_id": trip.id})
        matched = [
            row
            for row in collaborators
            if row.get("user_id") == user.id or (user.username and row.get("user_id") == user.username)
        ]
        if not matched:
            audit_logger.warning(
                "Trip permission denied",
                extra={
                    "event": "permission.denied",
                    "trip_id": trip.id,
                    "required_permission": permission.value,
                    "user_id": user.id,
                    "username": user.username,
                    "reason": "not_collaborator",
                },
            )
            raise ForbiddenError()
        best = max(PERMISSION_RANK[PermissionLevel(row["permission"])] for row in matched)
        if best < PERMISSION_RANK[permission]:
            audit_logger.warning(
                "Trip permission denied",
                extra={
                    "event": "permission.denied",
                    "trip_id": trip.id,
                    "required_permission": permission.value,
                    "user_id": user.id,
                    "username": user.username,
                    "reason": "insufficient_permission",
                },
            )
            raise ForbiddenError()

    async def _build_snapshot(self, trip_id: str) -> dict[str, Any]:
        trip = await self.db.get("trips", {"id": trip_id})
        days = await self.db.select("itinerary_days", {"trip_id": trip_id}, order_by="day_index.asc")
        items = await self.db.select("itinerary_items", {"trip_id": trip_id}, order_by="sort_order.asc")
        return jsonable_encoder({"trip": trip, "days": days, "items": items})

    def _validate_dates(self, start_date: date, end_date: date) -> None:
        if end_date < start_date:
            raise ValueError("结束日期不能早于开始日期")


def _snapshot_metrics(snapshot: dict[str, Any]) -> dict[str, float]:
    items = snapshot.get("items") or []
    days = snapshot.get("days") or []
    trip = snapshot.get("trip") or {}
    item_cost = sum(float(item.get("estimated_cost") or 0) for item in items)
    day_cost = sum(float(day.get("estimated_cost") or 0) for day in days)
    budget = float(trip.get("budget_total") or 0)
    distance = sum(float(day.get("estimated_distance") or 0) for day in days)
    places = len([item for item in items if item.get("type") not in {"transport", "rest"}])
    return {"cost": max(item_cost, day_cost, budget), "distance": distance, "places": float(places)}
