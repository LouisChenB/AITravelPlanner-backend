from __future__ import annotations

import unittest
from collections import Counter
from typing import Any

from app.core.security import CurrentUser
from app.services.expenses import ExpenseService


class CountingDatabase:
    def __init__(self) -> None:
        self.get_calls: Counter[str] = Counter()
        self.select_calls: Counter[str] = Counter()
        self.trip_id = "trip-1"
        self.day_id = "day-1"

    async def get(self, table: str, filters: dict[str, Any]) -> dict[str, Any] | None:
        self.get_calls[table] += 1
        if table == "trips" and filters == {"id": self.trip_id}:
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
            return [
                {
                    "id": self.day_id,
                    "trip_id": self.trip_id,
                    "date": "2026-06-16",
                    "day_index": 1,
                    "summary": "抵达南京",
                    "estimated_cost": 500,
                    "estimated_distance": 8,
                }
            ]
        if table == "itinerary_items":
            return [
                {
                    "id": "item-1",
                    "trip_id": self.trip_id,
                    "day_id": self.day_id,
                    "title": "夫子庙",
                    "type": "attraction",
                    "estimated_cost": 120,
                }
            ]
        if table == "expenses":
            return [
                {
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
            ]
        return []


class ExpenseServiceBudgetTests(unittest.IsolatedAsyncioTestCase):
    async def test_analyze_budget_reuses_trip_permission_lookup(self) -> None:
        db = CountingDatabase()
        service = ExpenseService(db, settings=object())

        result = await service.analyze_budget(
            CurrentUser(id="user-1", username="alice"),
            db.trip_id,
        )

        self.assertEqual(result.total_budget, 3000)
        self.assertEqual(result.actual_total, 80)
        self.assertEqual(db.get_calls["trips"], 1)

