from __future__ import annotations

import re
from html import unescape
from typing import Any

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError, NotFoundError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.common import PermissionLevel
from app.schemas.imports import (
    ImportedContent,
    ImportParseResponse,
    ImportTextRequest,
    ImportUrlRequest,
    MergeImportedContentPreviewRequest,
    MergeImportedContentRequest,
)
from app.schemas.itinerary import ItineraryItemCreate, ItineraryItemType, PlaceCandidate
from app.services.external import KimiClient
from app.services.trips import TripService


class ImportService:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.kimi = KimiClient(settings)
        self.trips = TripService(db)

    async def parse_text(self, user: CurrentUser, trip_id: str, payload: ImportTextRequest) -> ImportParseResponse:
        await self.trips.get_trip(user, trip_id, PermissionLevel.edit)
        parsed = await self._parse_with_kimi(payload.raw_text, payload.user_instruction)
        if not parsed:
            raise ExternalServiceError("Kimi", "未配置或未返回有效攻略解析结果")
        row = await self.db.insert(
            "imported_contents",
            {
                "trip_id": trip_id,
                "platform": payload.platform.value,
                "source_url": payload.source_url,
                "raw_text": payload.raw_text,
                "extracted_places": [place.model_dump(mode="json") for place in parsed["places"]],
                "extracted_tips": parsed["tips"],
                "credibility_notes": parsed["credibility_notes"],
            },
        )
        imported = ImportedContent(**row)
        return ImportParseResponse(
            imported_content=imported,
            places=parsed["places"],
            tips=parsed["tips"],
            credibility_notes=parsed["credibility_notes"],
        )

    async def parse_url(self, user: CurrentUser, trip_id: str, payload: ImportUrlRequest) -> ImportParseResponse:
        await self.trips.get_trip(user, trip_id, PermissionLevel.edit)
        fetched_text, fetch_note = await self._fetch_url_text(payload.source_url)
        raw_text = "\n\n".join(part for part in [fetched_text, payload.raw_text] if part).strip()
        if not raw_text:
            raise ExternalServiceError("攻略抓取", fetch_note or "网页内容为空，无法解析导入内容")
        if fetch_note:
            raw_text = f"{raw_text}\n\n读取说明：{fetch_note}"
        parsed = await self._parse_with_kimi(raw_text[:12000], payload.user_instruction)
        if not parsed:
            raise ExternalServiceError("Kimi", "未配置或未返回有效攻略解析结果")
        imported = ImportedContent(
            id="url-preview",
            trip_id=trip_id,
            platform=payload.platform,
            source_url=payload.source_url,
            raw_text=None,
            extracted_places=[place.model_dump(mode="json") for place in parsed["places"]],
            extracted_tips=parsed["tips"],
            credibility_notes=parsed["credibility_notes"],
            is_persisted=False,
        )
        return ImportParseResponse(
            imported_content=imported,
            places=parsed["places"],
            tips=parsed["tips"],
            credibility_notes=parsed["credibility_notes"],
        )

    async def list_imports(self, user: CurrentUser, trip_id: str) -> list[ImportedContent]:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        rows = await self.db.select("imported_contents", {"trip_id": trip_id}, order_by="created_at.desc")
        return [ImportedContent(**row) for row in rows]

    async def merge_import(
        self,
        user: CurrentUser,
        trip_id: str,
        import_id: str,
        payload: MergeImportedContentRequest,
    ) -> dict:
        await self.trips.get_trip(user, trip_id, PermissionLevel.edit)
        imported = await self.db.get("imported_contents", {"id": import_id, "trip_id": trip_id})
        if not imported:
            raise NotFoundError("导入内容")
        places = imported.get("extracted_places") or []
        return await self._merge_places(
            user=user,
            trip_id=trip_id,
            places=places,
            target_day_id=payload.target_day_id,
            selected_place_names=payload.selected_place_names,
            instruction=payload.instruction,
            source=f"import:{import_id}",
            version_note="合并导入内容",
        )

    async def merge_import_preview(
        self,
        user: CurrentUser,
        trip_id: str,
        payload: MergeImportedContentPreviewRequest,
    ) -> dict:
        await self.trips.get_trip(user, trip_id, PermissionLevel.edit)
        places = [place.model_dump(mode="json") for place in payload.places]
        return await self._merge_places(
            user=user,
            trip_id=trip_id,
            places=places,
            target_day_id=payload.target_day_id,
            selected_place_names=payload.selected_place_names,
            instruction=payload.instruction,
            source="import:preview",
            version_note="合并 URL 导入预览",
        )

    async def _merge_places(
        self,
        *,
        user: CurrentUser,
        trip_id: str,
        places: list[dict[str, Any]],
        target_day_id: str | None,
        selected_place_names: list[str] | None,
        instruction: str | None,
        source: str,
        version_note: str,
    ) -> dict:
        if selected_place_names:
            selected = set(selected_place_names)
            places = [place for place in places if place.get("name") in selected]
        if not places:
            return {"message": "没有可合并的地点", "created_items": []}
        day_id = target_day_id or await self._first_day_id(trip_id)
        day = await self._get_trip_day(day_id, trip_id)
        created = []
        for index, place in enumerate(places):
            item_payload = ItineraryItemCreate(
                title=place.get("name", "导入地点"),
                type=_safe_item_type(place.get("type")),
                address=place.get("address"),
                estimated_cost=place.get("estimated_cost"),
                notes=place.get("notes") or instruction,
                tags=place.get("tags") or ["导入"],
                source=source,
                sort_order=1000 + index,
            )
            item = await self.db.insert(
                "itinerary_items",
                {"trip_id": trip_id, "day_id": day["id"], **item_payload.model_dump(mode="json")},
            )
            created.append(item)
        await self.trips.save_version(user, trip_id, version_note)
        return {"message": "已合并导入内容", "created_items": created}

    async def _first_day_id(self, trip_id: str) -> str:
        days = await self.db.select("itinerary_days", {"trip_id": trip_id}, order_by="day_index.asc", limit=1)
        if not days:
            raise ValueError("计划还没有每日行程，请先创建或生成行程")
        return days[0]["id"]

    async def _get_trip_day(self, day_id: str, trip_id: str) -> dict:
        day = await self.db.get("itinerary_days", {"id": day_id})
        if not day or day.get("trip_id") != trip_id:
            raise NotFoundError("每日行程")
        return day

    async def _parse_with_kimi(self, raw_text: str, instruction: str | None) -> dict[str, Any] | None:
        data = await self.kimi.chat_json(
            "你是旅行攻略结构化解析器，负责从小红书/攻略文本中提取事实信息和主观评价。",
            f"""
文本：
{raw_text}

用户要求：
{instruction or "无"}

请返回 JSON：
{{
  "places": [
    {{"name": "地点名", "type": "attraction|restaurant|hotel|photo_spot|shopping|other", "address": null, "tags": [], "estimated_cost": 55, "notes": ""}}
  ],
  "tips": ["排队/预约/避坑/路线建议"],
  "credibility_notes": ["哪些是事实，哪些是主观评价，哪些需要地图或营业时间校验"]
}}
其中 estimated_cost 必须是以人民币元为单位的数字或 null，不要返回“55元/人”等文本。
""",
        )
        if not data:
            return None
        places = [
            PlaceCandidate(
                name=place.get("name", "未命名地点"),
                type=_safe_item_type(place.get("type")),
                address=place.get("address"),
                tags=place.get("tags") or [],
                estimated_cost=_normalize_estimated_cost(place.get("estimated_cost")),
                notes=place.get("notes"),
            )
            for place in data.get("places", [])
        ]
        return {
            "places": places,
            "tips": data.get("tips", []),
            "credibility_notes": data.get("credibility_notes", []),
        }

    async def _fetch_url_text(self, url: str) -> tuple[str, str | None]:
        try:
            async with httpx.AsyncClient(
                timeout=15.0,
                follow_redirects=True,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 AppleWebKit/537.36 "
                        "(KHTML, like Gecko) AITravelPlanner/0.1 Safari/537.36"
                    )
                },
            ) as client:
                response = await client.get(url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            return "", f"后端无法读取该链接：{exc}"

        text = response.text
        content_type = response.headers.get("content-type", "")
        if "html" not in content_type.lower():
            return _normalize_text(text)[:10000], None
        return _html_to_text(text)[:10000], None


def _safe_item_type(value: str | None) -> ItineraryItemType:
    try:
        return ItineraryItemType(value or "other")
    except ValueError:
        return ItineraryItemType.other


def _normalize_estimated_cost(value: Any) -> float | None:
    if value in (None, ""):
        return None
    if isinstance(value, int | float):
        return float(value) if value >= 0 else None
    if not isinstance(value, str):
        return None
    numbers = re.findall(r"\d+(?:\.\d+)?", value)
    if not numbers:
        return None
    parsed = [float(number) for number in numbers]
    cost = sum(parsed[:2]) / 2 if len(parsed) >= 2 else parsed[0]
    return cost if cost >= 0 else None


def _html_to_text(html: str) -> str:
    text = re.sub(r"(?is)<(script|style|noscript|svg|canvas).*?>.*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return _normalize_text(unescape(text))


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()
