from __future__ import annotations

import asyncio
import unittest
from collections import Counter
from types import SimpleNamespace
from typing import Any

from app.core.security import CurrentUser
from app.schemas.common import ExportType
from app.schemas.exports import ExportRequest
from app.schemas.imports import MergeImportedContentRequest
from app.services.auth import AuthService
from app.services.exports import ExportService
from app.services.imports import ImportService
from app.services.users import UserService
from app.services.workspace import WorkspaceService


class RequestCountingDatabase:
    def __init__(self) -> None:
        self.trip_id = "trip-1"
        self.day_id = "day-1"
        self.import_id = "import-1"
        self.get_calls: Counter[str] = Counter()
        self.select_calls: Counter[str] = Counter()
        self.insert_calls: Counter[str] = Counter()
        self.update_calls: Counter[str] = Counter()
        self.inserted_items: list[dict[str, Any]] = []

    def trip_row(self) -> dict[str, Any]:
        return {
            "id": self.trip_id,
            "owner_id": "user-1",
            "title": "南京三日游",
            "destination": "南京",
            "departure_city": "上海",
            "start_date": "2026-06-16",
            "end_date": "2026-06-18",
            "traveler_count": 2,
            "budget_total": 3000,
            "status": "planning",
            "style_tags": [],
        }

    def day_row(self) -> dict[str, Any]:
        return {
            "id": self.day_id,
            "trip_id": self.trip_id,
            "date": "2026-06-16",
            "day_index": 1,
            "summary": "抵达南京",
            "estimated_cost": 500,
            "estimated_distance": 8,
        }

    def item_row(self, item_id: str = "item-1") -> dict[str, Any]:
        return {
            "id": item_id,
            "trip_id": self.trip_id,
            "day_id": self.day_id,
            "title": "夫子庙",
            "type": "attraction",
            "estimated_cost": 120,
            "sort_order": 0,
            "source": "manual",
        }

    def expense_row(self) -> dict[str, Any]:
        return {
            "id": "expense-1",
            "trip_id": self.trip_id,
            "user_id": "user-1",
            "amount": 80,
            "currency": "CNY",
            "category": "food",
            "participants": ["user-1"],
            "split_rule": "equal",
            "source": "manual",
        }

    async def get(self, table: str, filters: dict[str, Any]) -> dict[str, Any] | None:
        self.get_calls[table] += 1
        if table == "trips" and filters == {"id": self.trip_id}:
            return self.trip_row()
        if table == "itinerary_days" and filters == {"id": self.day_id}:
            return self.day_row()
        if table == "imported_contents" and filters == {"id": self.import_id, "trip_id": self.trip_id}:
            return {
                "id": self.import_id,
                "trip_id": self.trip_id,
                "platform": "other",
                "extracted_places": [
                    {"name": "老门东", "type": "attraction", "tags": ["历史街区"]},
                    {"name": "南京大牌档", "type": "restaurant", "tags": ["美食"]},
                ],
                "extracted_tips": ["避开饭点"],
                "credibility_notes": ["来自攻略正文"],
            }
        return None

    async def select(
        self,
        table: str,
        filters: dict[str, Any] | None = None,
        *,
        select: str = "*",
        order_by: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        del select, order_by, limit
        self.select_calls[table] += 1
        if filters != {"trip_id": self.trip_id}:
            return []
        if table == "itinerary_days":
            return [self.day_row()]
        if table == "itinerary_items":
            return [self.item_row()]
        if table == "expenses":
            return [self.expense_row()]
        if table == "imported_contents":
            return [
                {
                    "id": self.import_id,
                    "trip_id": self.trip_id,
                    "platform": "other",
                    "extracted_places": [{"name": "老门东"}],
                    "extracted_tips": ["避开饭点"],
                    "credibility_notes": ["来自攻略正文"],
                }
            ]
        if table == "trip_collaborators":
            return [
                {
                    "id": "collab-1",
                    "trip_id": self.trip_id,
                    "user_id": "friend",
                    "role": "member",
                    "permission": "view",
                }
            ]
        if table == "trip_versions":
            return []
        return []

    async def insert(self, table: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.insert_calls[table] += 1
        if table == "export_jobs":
            return {
                "id": "export-1",
                "trip_id": payload["trip_id"],
                "user_id": payload["user_id"],
                "export_type": payload["export_type"],
                "status": payload["status"],
                "title": payload.get("title"),
            }
        if table == "itinerary_items":
            row = {
                "id": f"imported-item-{self.insert_calls[table]}",
                "trip_id": payload["trip_id"],
                "day_id": payload["day_id"],
                "title": payload["title"],
                "type": payload.get("type", "other"),
                "estimated_cost": payload.get("estimated_cost"),
                "sort_order": payload.get("sort_order", 0),
                "source": payload.get("source", "manual"),
                "tags": payload.get("tags") or [],
            }
            self.inserted_items.append(row)
            return row
        if table == "trip_versions":
            return {
                "id": "version-1",
                "trip_id": payload["trip_id"],
                "version_number": payload["version_number"],
                "title": payload["title"],
                "reason": payload.get("reason"),
                "snapshot": payload["snapshot"],
            }
        raise AssertionError(f"unexpected insert into {table}")

    async def update(
        self, table: str, filters: dict[str, Any], payload: dict[str, Any]
    ) -> list[dict[str, Any]]:
        self.update_calls[table] += 1
        if table == "export_jobs":
            return [
                {
                    "id": filters["id"],
                    "trip_id": self.trip_id,
                    "user_id": "user-1",
                    "export_type": "markdown",
                    "status": payload["status"],
                    "title": "导出",
                    "file_url": payload.get("file_url"),
                    "content": payload.get("content"),
                    "error": payload.get("error"),
                }
            ]
        return []


class BootstrapDatabase:
    def __init__(self) -> None:
        self.get_calls: Counter[str] = Counter()
        self.select_calls: Counter[str] = Counter()

    async def get(self, table: str, filters: dict[str, Any]) -> dict[str, Any] | None:
        self.get_calls[table] += 1
        if table == "profiles" and filters == {"id": "user-1"}:
            return {
                "id": "user-1",
                "nickname": "Alice",
                "preferences": ["博物馆"],
                "dietary_restrictions": [],
            }
        return None

    async def select(
        self,
        table: str,
        filters: dict[str, Any] | None = None,
        *,
        select: str = "*",
        order_by: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        del select, order_by, limit
        self.select_calls[table] += 1
        if table == "agent_memories" and filters == {"user_id": "user-1"}:
            return [
                {
                    "id": "memory-1",
                    "user_id": "user-1",
                    "memory_type": "preference",
                    "content": {"likes": ["博物馆"]},
                    "confidence": 0.8,
                    "source": "profile",
                }
            ]
        if table == "trips" and filters == {"owner_id": "user-1"}:
            return [
                {
                    "id": "trip-1",
                    "owner_id": "user-1",
                    "title": "南京三日游",
                    "destination": "南京",
                    "departure_city": "上海",
                    "start_date": "2026-06-16",
                    "end_date": "2026-06-18",
                    "traveler_count": 2,
                    "budget_total": 3000,
                    "status": "planning",
                    "style_tags": [],
                }
            ]
        if table == "trip_collaborators" and filters == {"user_id": "user-1"}:
            return []
        return []

    async def upsert(self, table: str, payload: dict[str, Any], on_conflict: str) -> dict[str, Any]:
        raise AssertionError(f"unexpected upsert into {table} on {on_conflict}: {payload}")


class AuthLookupDatabase:
    def __init__(self, *, delay_seconds: float = 0) -> None:
        self.get_calls: Counter[str] = Counter()
        self.delay_seconds = delay_seconds

    async def get(self, table: str, filters: dict[str, Any]) -> dict[str, Any] | None:
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)
        self.get_calls[table] += 1
        if table == "auth_sessions":
            return {
                "id": "session-1",
                "user_id": "user-1",
                "token_hash": filters["token_hash"],
                "expires_at": "2099-01-01T00:00:00Z",
                "revoked_at": None,
            }
        if table == "auth_users" and filters == {"id": "user-1"}:
            return {
                "id": "user-1",
                "username": "alice",
                "nickname": "Alice",
                "disabled": False,
            }
        return None


class RequestOptimizationTests(unittest.IsolatedAsyncioTestCase):
    async def test_current_user_from_token_reuses_recent_token_lookup(self) -> None:
        db = AuthLookupDatabase()
        settings = SimpleNamespace(auth_user_cache_ttl_seconds=5)

        first = await AuthService(db, settings).current_user_from_token("token-for-cache-test")
        second = await AuthService(db, settings).current_user_from_token("token-for-cache-test")

        self.assertEqual(first.id, "user-1")
        self.assertEqual(second.id, "user-1")
        self.assertEqual(db.get_calls["auth_sessions"], 1)
        self.assertEqual(db.get_calls["auth_users"], 1)

    async def test_current_user_from_token_deduplicates_concurrent_lookup(self) -> None:
        db = AuthLookupDatabase(delay_seconds=0.01)
        settings = SimpleNamespace(auth_user_cache_ttl_seconds=5)

        users = await asyncio.gather(
            *[
                AuthService(db, settings).current_user_from_token("token-for-concurrent-cache-test")
                for _ in range(5)
            ]
        )

        self.assertEqual({user.id for user in users}, {"user-1"})
        self.assertEqual(db.get_calls["auth_sessions"], 1)
        self.assertEqual(db.get_calls["auth_users"], 1)

    async def test_user_bootstrap_returns_initial_screen_data_in_one_service_call(self) -> None:
        db = BootstrapDatabase()
        result = await UserService(db).get_bootstrap(CurrentUser(id="user-1", username="alice"))

        self.assertEqual(result.profile.nickname, "Alice")
        self.assertEqual(len(result.memories), 1)
        self.assertEqual(len(result.trips), 1)
        self.assertEqual(db.get_calls["profiles"], 1)
        self.assertEqual(db.select_calls["agent_memories"], 1)
        self.assertEqual(db.select_calls["trips"], 1)

    async def test_workspace_load_reuses_single_trip_permission_lookup(self) -> None:
        db = RequestCountingDatabase()
        result = await WorkspaceService(db).get_workspace(
            CurrentUser(id="user-1", username="alice"),
            db.trip_id,
        )

        self.assertEqual(result.trip.id, db.trip_id)
        self.assertEqual(len(result.itinerary.days), 1)
        self.assertEqual(len(result.expenses), 1)
        self.assertEqual(len(result.imports), 1)
        self.assertEqual(len(result.collaborators), 1)
        self.assertEqual(db.get_calls["trips"], 1)

    async def test_export_reuses_loaded_trip_for_itinerary_and_expenses(self) -> None:
        db = RequestCountingDatabase()
        service = ExportService(db, settings=object())
        service.storage = object()

        result = await service.create_export(
            CurrentUser(id="user-1", username="alice"),
            db.trip_id,
            ExportRequest(export_type=ExportType.markdown, title="导出"),
        )

        self.assertEqual(result.status, "completed")
        self.assertEqual(db.get_calls["trips"], 1)

    async def test_merge_import_batches_permission_and_version_work(self) -> None:
        db = RequestCountingDatabase()
        service = ImportService(db, settings=object())

        result = await service.merge_import(
            CurrentUser(id="user-1", username="alice"),
            db.trip_id,
            db.import_id,
            MergeImportedContentRequest(target_day_id=db.day_id),
        )

        self.assertEqual(result["message"], "已合并导入内容")
        self.assertEqual(len(result["created_items"]), 2)
        self.assertEqual(db.get_calls["trips"], 2)  # permission + single version snapshot
        self.assertEqual(db.get_calls["itinerary_days"], 1)
        self.assertEqual(db.select_calls["trip_versions"], 1)
