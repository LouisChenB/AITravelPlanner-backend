from __future__ import annotations

import json
import logging
import re
from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.agent import (
    AgentChatRequest,
    AgentChatResponse,
    BudgetGuardianRequest,
    DynamicAdjustRequest,
    DynamicAdjustResponse,
    GeneratedItineraryResponse,
    GenerateItineraryRequest,
    ParsedTravelRequirement,
    TravelRequirementInput,
)
from app.schemas.expenses import BudgetAnalysisResponse
from app.schemas.itinerary import (
    ItineraryDayCreate,
    ItineraryItemCreate,
    ItineraryItemType,
    PlaceCandidate,
)
from app.schemas.trips import TripCreate, TripStatus
from app.services.budget import BudgetService
from app.services.expenses import ExpenseService
from app.services.external import KimiClient
from app.services.itinerary import ItineraryService
from app.services.trips import TripService
from app.services.users import UserService

logger = logging.getLogger(__name__)

_LIST_REQUIREMENT_FIELDS = (
    "population",
    "preferences",
    "restrictions",
    "must_go",
    "avoid",
    "missing_fields",
)
_OPTIONAL_TEXT_REQUIREMENT_FIELDS = (
    "destination",
    "departure_city",
    "accommodation_preference",
    "food_preference",
    "transport_preference",
    "pace",
)


class AgentService:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.kimi = KimiClient(settings)
        self.trips = TripService(db)
        self.itinerary = ItineraryService(db)
        self.users = UserService(db)
        self.budget = BudgetService()

    async def parse_requirement(self, user: CurrentUser, payload: TravelRequirementInput) -> ParsedTravelRequirement:
        await self.users.get_or_create_profile(user)
        data = await self.kimi.chat_json(
            "你是旅行需求理解助手，负责把自然语言解析为结构化旅行需求。",
            f"""
用户输入：{payload.text}
上下文：{payload.context}
请返回字段：destination, departure_city, start_date, end_date, days, traveler_count,
population, budget_total, preferences, restrictions, must_go, avoid,
accommodation_preference, food_preference, transport_preference, pace, missing_fields。
日期使用 YYYY-MM-DD，无法确认的字段返回 null 或空数组。
""",
        )
        if data:
            _log_full_llm_response("agent.parse_requirement.llm_response", data)
            normalized = _normalize_parsed_requirement_data(data)
            try:
                return ParsedTravelRequirement(**normalized)
            except ValidationError as exc:
                logger.warning(
                    "LLM parse requirement validation failed: %s; response=%s",
                    exc,
                    json.dumps(data, ensure_ascii=False, default=str),
                    extra={"event": "agent.parse_requirement.validation_failed"},
                )
                raise ExternalServiceError(
                    "Kimi",
                    "返回的需求解析结果结构不合法",
                    {"validation_errors": exc.errors()},
                ) from exc
        raise ExternalServiceError("Kimi", "未配置或未返回有效需求解析结果")

    async def generate_itinerary(
        self, user: CurrentUser, payload: GenerateItineraryRequest
    ) -> GeneratedItineraryResponse:
        await self.users.get_or_create_profile(user)
        llm_plan = await self._generate_with_kimi(payload)
        if not llm_plan:
            raise ExternalServiceError("Kimi", "未配置或未返回有效行程 JSON")
        plan = llm_plan

        trip = await self.trips.create_trip(
            user,
            TripCreate(
                title=plan["trip_title"],
                destination=payload.destination,
                departure_city=payload.departure_city,
                start_date=payload.start_date,
                end_date=payload.end_date,
                traveler_count=payload.traveler_count,
                budget_total=payload.budget_total,
                status=TripStatus.planning,
                style_tags=payload.style_tags or payload.preferences,
                pace=payload.pace,
            ),
            save_version=False,
        )

        for day_plan in plan["days"]:
            day_payload = ItineraryDayCreate(
                date=day_plan["date"],
                day_index=day_plan["day_index"],
                summary=day_plan.get("summary"),
                estimated_cost=day_plan.get("estimated_cost"),
                estimated_distance=day_plan.get("estimated_distance"),
                notes=day_plan.get("notes"),
            )
            day = await self.db.insert(
                "itinerary_days",
                {"trip_id": trip.id, **day_payload.model_dump(mode="json")},
            )
            for index, item_plan in enumerate(day_plan.get("items", [])):
                item_payload = ItineraryItemCreate(
                    title=item_plan["title"],
                    type=ItineraryItemType(item_plan.get("type", "other")),
                    address=item_plan.get("address"),
                    start_time=item_plan.get("start_time"),
                    end_time=item_plan.get("end_time"),
                    estimated_duration=item_plan.get("estimated_duration"),
                    estimated_cost=item_plan.get("estimated_cost"),
                    transport_to_next=item_plan.get("transport_to_next"),
                    source=item_plan.get("source", "agent"),
                    notes=item_plan.get("notes"),
                    tags=item_plan.get("tags", []),
                    sort_order=index,
                )
                await self.db.insert(
                    "itinerary_items",
                    {
                        "trip_id": trip.id,
                        "day_id": day["id"],
                        **item_payload.model_dump(mode="json"),
                    },
                )

        itinerary = await self.itinerary.get_itinerary(user, trip.id)
        await self.trips.save_version(user, trip.id, "AI 生成初版行程")
        return GeneratedItineraryResponse(
            trip=trip,
            itinerary=itinerary.model_dump(mode="json"),
            budget=self.budget.estimate_from_itinerary(trip, itinerary),
            assumptions=plan.get("assumptions", []),
            alternatives=plan.get("alternatives", {}),
        )

    async def chat(self, user: CurrentUser, payload: AgentChatRequest) -> AgentChatResponse:
        trip_context = ""
        if payload.trip_id:
            trip = await self.trips.get_trip(user, payload.trip_id)
            trip_context = f"当前计划：{trip.title}，目的地 {trip.destination}。"
        answer = await self.kimi.chat_text(
            "你是 AI 旅行搭子，回答要具体、可执行，并在需要时给出修改建议。",
            f"{trip_context}\n短期记忆：{payload.short_term_memory}\n用户：{payload.message}",
        )
        if not answer:
            raise ExternalServiceError("Kimi", "未配置或未返回对话结果")
        return AgentChatResponse(
            conversation_id=payload.conversation_id or str(uuid4()),
            answer=answer,
            suggested_actions=self._suggested_actions(payload.message),
        )

    async def dynamic_adjust(self, user: CurrentUser, payload: DynamicAdjustRequest) -> DynamicAdjustResponse:
        trip = await self.trips.get_trip(user, payload.trip_id)
        data = await self.kimi.chat_json(
            "你是旅行动态调整助手，必须基于用户状态返回可执行 JSON，不要编造具体地点事实。",
            f"""
当前计划：{trip.model_dump(mode="json")}
当前位置：{payload.current_location}
当前状态：{payload.state}
用户指令：{payload.instruction}

请返回 JSON：
{{
  "summary": "调整摘要",
  "place_candidates": [
    {{"name": "地点名", "type": "attraction|restaurant|hotel|transport|photo_spot|rest|shopping|other", "address": null, "tags": [], "notes": ""}}
  ],
  "schedule_changes": [{{"action": "动作", "detail": "说明"}}],
  "reminders": ["提醒"]
}}
如果无法确认具体地点，place_candidates 返回空数组，只给出 schedule_changes 和 reminders。
""",
        )
        if not data:
            raise ExternalServiceError("Kimi", "未配置或未返回有效动态调整结果")
        candidates = [
            PlaceCandidate(
                name=place["name"],
                type=ItineraryItemType(place.get("type", "other")),
                address=place.get("address"),
                tags=place.get("tags") or [],
                notes=place.get("notes"),
            )
            for place in data.get("place_candidates", [])
            if place.get("name")
        ]
        return DynamicAdjustResponse(
            summary=data.get("summary") or "已生成动态调整建议。",
            place_candidates=candidates,
            schedule_changes=data.get("schedule_changes", []),
            reminders=data.get("reminders", []),
        )

    async def budget_guardian(
        self, user: CurrentUser, payload: BudgetGuardianRequest
    ) -> BudgetAnalysisResponse:
        analysis = await ExpenseService(self.db, self.settings).analyze_budget(user, payload.trip_id)
        if payload.hard_limit and analysis.actual_total > payload.hard_limit:
            analysis.suggestions.insert(0, f"已超过硬性预算上限 {payload.hard_limit:.2f} 元，请立即压缩后续支出。")
        elif payload.mode == "strict":
            analysis.suggestions.insert(0, "严格模式：后续优先推荐免费景点、公共交通和平价餐厅。")
        return analysis

    async def _generate_with_kimi(self, payload: GenerateItineraryRequest) -> dict[str, Any] | None:
        data = await self.kimi.chat_json(
            "你是资深旅行规划 Agent，需要生成可执行、低幻觉、可落库的精简 JSON 行程。",
            f"""
需求：{payload.model_dump(mode="json")}
请严格控制长度：每天最多 4 个 items，总 items 最多 16 个；notes 每项不超过 35 个中文字符。
请按如下 JSON 返回：
{{
  "trip_title": "标题",
  "days": [
    {{
      "date": "YYYY-MM-DD",
      "day_index": 1,
      "summary": "当天概要",
      "estimated_cost": 500,
      "estimated_distance": 8,
      "notes": "注意事项",
      "items": [
        {{"title": "地点/活动", "type": "attraction|restaurant|hotel|transport|photo_spot|rest|shopping|other", "start_time": "09:00:00", "end_time": "11:00:00", "estimated_duration": 120, "estimated_cost": 80, "notes": "", "tags": []}}
      ]
    }}
  ],
  "assumptions": [],
  "alternatives": {{"rainy_day": "", "low_budget": "", "relaxed": "", "compact": ""}}
}}
""",
            max_tokens=3500,
        )
        if not data or not data.get("days"):
            return None
        return data

    def _suggested_actions(self, message: str) -> list[str]:
        actions = []
        if "轻松" in message or "太赶" in message:
            actions.append("生成轻松版行程")
        if "预算" in message or "省钱" in message:
            actions.append("运行预算守护分析")
        if "下雨" in message:
            actions.append("切换雨天方案")
        return actions


def _log_full_llm_response(event: str, data: dict[str, Any]) -> None:
    logger.info(
        "LLM response content: %s",
        json.dumps(data, ensure_ascii=False, default=str),
        extra={"event": event},
    )


def _normalize_parsed_requirement_data(data: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(data)
    for field in _LIST_REQUIREMENT_FIELDS:
        normalized[field] = _normalize_string_list(normalized.get(field))
    for field in _OPTIONAL_TEXT_REQUIREMENT_FIELDS:
        normalized[field] = _normalize_optional_text(normalized.get(field))
    for field in ("start_date", "end_date"):
        normalized[field] = _normalize_date_value(normalized.get(field))
    for field in ("days", "traveler_count"):
        normalized[field] = _normalize_positive_int(normalized.get(field))
    normalized["budget_total"] = _normalize_non_negative_float(normalized.get("budget_total"))
    return normalized


def _normalize_string_list(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in re.split(r"[,，、;；]", value) if item.strip()]
    return [str(value).strip()] if str(value).strip() else []


def _normalize_optional_text(value: Any) -> str | None:
    if isinstance(value, list):
        items = [str(item).strip() for item in value if str(item).strip()]
        return "、".join(items) if items else None
    value = _blank_to_none(value)
    if value is None:
        return None
    return str(value).strip() or None


def _blank_to_none(value: Any) -> Any:
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _normalize_date_value(value: Any) -> Any:
    value = _blank_to_none(value)
    if not isinstance(value, str):
        return value
    match = re.fullmatch(r"(\d{4})年(\d{1,2})月(\d{1,2})日?", value.strip())
    if match:
        year, month, day = match.groups()
        return f"{year}-{int(month):02d}-{int(day):02d}"
    return value


def _normalize_positive_int(value: Any) -> int | None:
    value = _blank_to_none(value)
    if value is None:
        return None
    if isinstance(value, str):
        match = re.search(r"\d+", value)
        if not match:
            return None
        value = match.group()
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 1 else None


def _normalize_non_negative_float(value: Any) -> float | None:
    value = _blank_to_none(value)
    if value is None:
        return None
    if isinstance(value, str):
        match = re.search(r"\d+(?:\.\d+)?", value)
        if not match:
            return None
        value = match.group()
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None
