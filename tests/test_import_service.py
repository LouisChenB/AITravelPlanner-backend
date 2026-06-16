from __future__ import annotations

import unittest
from collections import Counter
from typing import Any

from app.core.security import CurrentUser
from app.schemas.imports import (
    ImportUrlRequest,
    MergeImportedContentPreviewRequest,
    MergeImportedContentRequest,
)
from app.schemas.itinerary import PlaceCandidate
from app.services.imports import ImportService


class FakeKimiClient:
    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response

    async def chat_json(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        return self.response


class MergeImportDatabase:
    def __init__(self) -> None:
        self.trip_id = "trip-1"
        self.day_id = "day-1"
        self.import_id = "import-1"
        self.inserts: Counter[str] = Counter()
        self.items: list[dict[str, Any]] = []
        self.versions: list[dict[str, Any]] = []

    async def get(self, table: str, filters: dict[str, Any]) -> dict[str, Any] | None:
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
        if table == "imported_contents" and filters == {"id": self.import_id, "trip_id": self.trip_id}:
            return {
                "id": self.import_id,
                "trip_id": self.trip_id,
                "platform": "xiaohongshu",
                "source_url": "https://example.com/post",
                "raw_text": "南京攻略",
                "extracted_places": [
                    {
                        "name": "夫子庙",
                        "type": "attraction",
                        "tags": ["夜景"],
                        "notes": "晚上去",
                    },
                    {
                        "name": "文德食府",
                        "type": "restaurant",
                        "tags": ["鸭血粉丝汤"],
                        "notes": "午餐",
                    },
                ],
                "extracted_tips": [],
                "credibility_notes": [],
            }
        if table == "itinerary_days" and filters == {"id": self.day_id}:
            return {
                "id": self.day_id,
                "trip_id": self.trip_id,
                "date": "2026-06-16",
                "day_index": 1,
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
        if filters != {"trip_id": self.trip_id}:
            return []
        if table == "itinerary_days":
            return [
                {
                    "id": self.day_id,
                    "trip_id": self.trip_id,
                    "date": "2026-06-16",
                    "day_index": 1,
                }
            ]
        if table == "itinerary_items":
            return self.items
        if table == "trip_versions":
            return self.versions
        return []

    async def insert(self, table: str, data: dict[str, Any]) -> dict[str, Any]:
        self.inserts[table] += 1
        row = {"id": f"{table}-{self.inserts[table]}", **data}
        if table == "itinerary_items":
            self.items.append(row)
        if table == "trip_versions":
            self.versions.append(row)
        return row


class ImportServiceMergeTests(unittest.IsolatedAsyncioTestCase):
    async def test_parse_with_kimi_normalizes_human_cost_strings(self) -> None:
        service = ImportService(db=object(), settings=object())
        service.kimi = FakeKimiClient(
            {
                "places": [
                    {
                        "name": "林家豆米火锅",
                        "type": "restaurant",
                        "address": None,
                        "tags": ["豆米火锅"],
                        "estimated_cost": "55元/人",
                        "notes": "汤底拌饭很好吃",
                    },
                    {
                        "name": "金顶山小耳朵清水烫",
                        "type": "restaurant",
                        "address": None,
                        "tags": ["清水烫"],
                        "estimated_cost": "约28元/人",
                        "notes": "强推清汤锅底",
                    },
                ],
                "tips": ["排队信息需校验"],
                "credibility_notes": ["费用为原文估算"],
            }
        )

        result = await service._parse_with_kimi("贵阳攻略", None)

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["places"][0].estimated_cost, 55.0)
        self.assertEqual(result["places"][1].estimated_cost, 28.0)

    async def test_parse_url_returns_preview_without_saving_import_history(self) -> None:
        db = MergeImportDatabase()
        service = ImportService(db, settings=object())

        async def fake_fetch_url_text(url: str) -> tuple[str, str | None]:
            self.assertEqual(url, "https://example.com/post")
            return "南京攻略正文", None

        async def fake_parse_with_kimi(raw_text: str, instruction: str | None) -> dict[str, Any]:
            self.assertEqual(raw_text, "南京攻略正文")
            self.assertEqual(instruction, "更轻松一点")
            return {
                "places": [PlaceCandidate(name="玄武湖", type="attraction", tags=["散步"], notes="适合下午")],
                "tips": ["避开周末傍晚"],
                "credibility_notes": ["地点为事实，体验为主观评价"],
            }

        service._fetch_url_text = fake_fetch_url_text  # type: ignore[method-assign]
        service._parse_with_kimi = fake_parse_with_kimi  # type: ignore[method-assign]

        result = await service.parse_url(
            CurrentUser(id="user-1", username="alice"),
            db.trip_id,
            ImportUrlRequest(
                source_url="https://example.com/post",
                user_instruction="更轻松一点",
            ),
        )

        self.assertEqual(db.inserts["imported_contents"], 0)
        self.assertEqual(result.imported_content.id, "url-preview")
        self.assertFalse(result.imported_content.is_persisted)
        self.assertEqual(result.imported_content.extracted_places[0]["name"], "玄武湖")

    async def test_merge_import_preview_creates_items_without_saving_import_history(self) -> None:
        db = MergeImportDatabase()
        service = ImportService(db, settings=object())

        result = await service.merge_import_preview(
            CurrentUser(id="user-1", username="alice"),
            db.trip_id,
            MergeImportedContentPreviewRequest(
                target_day_id=db.day_id,
                places=[PlaceCandidate(name="玄武湖", type="attraction", tags=["散步"], notes="适合下午")],
                selected_place_names=["玄武湖"],
                instruction="安排轻松一点",
            ),
        )

        self.assertEqual(len(result["created_items"]), 1)
        self.assertEqual(db.inserts["imported_contents"], 0)
        self.assertEqual(db.inserts["itinerary_items"], 1)
        self.assertEqual(db.inserts["trip_versions"], 1)
        self.assertEqual(db.items[0]["source"], "import:preview")

    async def test_merge_import_saves_one_version_for_batch(self) -> None:
        db = MergeImportDatabase()
        service = ImportService(db, settings=object())

        result = await service.merge_import(
            CurrentUser(id="user-1", username="alice"),
            db.trip_id,
            db.import_id,
            MergeImportedContentRequest(target_day_id=db.day_id),
        )

        self.assertEqual(len(result["created_items"]), 2)
        self.assertEqual(db.inserts["itinerary_items"], 2)
        self.assertEqual(db.inserts["trip_versions"], 1)
