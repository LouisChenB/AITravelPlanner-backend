from __future__ import annotations

import re
from datetime import timedelta
from typing import Any
from uuid import uuid4

from app.core.config import Settings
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
            return ParsedTravelRequirement(**data)
        return self._fallback_parse(payload.text)

    async def generate_itinerary(
        self, user: CurrentUser, payload: GenerateItineraryRequest
    ) -> GeneratedItineraryResponse:
        await self.users.get_or_create_profile(user)
        llm_plan = await self._generate_with_kimi(payload)
        plan = llm_plan or self._fallback_plan(payload)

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
        )

        for day_plan in plan["days"]:
            day = await self.itinerary.create_day(
                user,
                trip.id,
                ItineraryDayCreate(
                    date=day_plan["date"],
                    day_index=day_plan["day_index"],
                    summary=day_plan.get("summary"),
                    estimated_cost=day_plan.get("estimated_cost"),
                    estimated_distance=day_plan.get("estimated_distance"),
                    notes=day_plan.get("notes"),
                ),
            )
            for index, item_plan in enumerate(day_plan.get("items", [])):
                await self.itinerary.create_item(
                    user,
                    day.id,
                    ItineraryItemCreate(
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
                    ),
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
            answer = self._fallback_chat(payload.message)
        return AgentChatResponse(
            conversation_id=payload.conversation_id or str(uuid4()),
            answer=answer,
            suggested_actions=self._suggested_actions(payload.message),
        )

    async def dynamic_adjust(self, user: CurrentUser, payload: DynamicAdjustRequest) -> DynamicAdjustResponse:
        trip = await self.trips.get_trip(user, payload.trip_id)
        state = f"{payload.state or ''} {payload.instruction or ''}"
        candidates: list[PlaceCandidate] = []
        reminders = []
        changes = []
        if any(word in state for word in ["雨", "下雨", "天气"]):
            candidates.append(
                PlaceCandidate(
                    name=f"{trip.destination}室内博物馆/商场",
                    type=ItineraryItemType.attraction,
                    tags=["雨天备选", "室内"],
                    notes="建议优先用高德查询营业时间和距离。",
                )
            )
            reminders.append("带伞，减少户外步行，提前确认室内场馆闭馆时间。")
        if any(word in state for word in ["累", "慢", "休息", "走不动"]):
            candidates.append(
                PlaceCandidate(
                    name=f"{trip.destination}附近咖啡馆或酒店休息",
                    type=ItineraryItemType.rest,
                    tags=["低强度", "休息"],
                    notes="将连续景点拆开，中间保留 60-90 分钟休息。",
                )
            )
            changes.append({"action": "reduce_pace", "detail": "减少一个非必去景点，增加休息时间。"})
        if any(word in state for word in ["预算", "超支", "省钱"]):
            reminders.append("开启预算守护：优先替换高价餐厅、减少打车、增加免费景点。")
            changes.append({"action": "budget_guardian", "detail": "把下一餐控制在人均 60 元以内。"})
        if not candidates and not changes:
            changes.append({"action": "recheck_schedule", "detail": "根据当前位置和剩余时间重新排序下一个地点。"})
        return DynamicAdjustResponse(
            summary="已根据当前状态生成动态调整建议。",
            place_candidates=candidates,
            schedule_changes=changes,
            reminders=reminders,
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
            "你是资深旅行规划 Agent，需要生成可执行、低幻觉、可落库的 JSON 行程。",
            f"""
需求：{payload.model_dump(mode="json")}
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
        )
        if not data or not data.get("days"):
            return None
        return data

    def _fallback_parse(self, text: str) -> ParsedTravelRequirement:
        destination = None
        match = re.search(
            r"去([\u4e00-\u9fa5A-Za-z]{2,20}?)(?:玩|旅行|旅游|[一二三四五六七八九十\d]+天)",
            text,
        )
        if match:
            destination = match.group(1)
        day_match = re.search(r"([一二三四五六七八九十\d]+)天", text)
        days = _parse_number(day_match.group(1)) if day_match else None
        budget_match = re.search(r"预算[^\d]*(\d+)", text)
        people_match = re.search(r"(\d+)个?人", text)
        preferences = [word for word in ["美食", "火锅", "拍照", "亲子", "自然", "人文", "购物"] if word in text]
        restrictions = [word for word in ["不吃辣", "少走路", "无障碍", "不要太赶"] if word in text]
        missing = [field for field, value in {"destination": destination, "days": days}.items() if not value]
        return ParsedTravelRequirement(
            destination=destination,
            days=days,
            traveler_count=int(people_match.group(1)) if people_match else None,
            budget_total=float(budget_match.group(1)) if budget_match else None,
            preferences=preferences,
            restrictions=restrictions,
            pace="relaxed" if "轻松" in text or "不要太赶" in text else None,
            missing_fields=missing,
        )

    def _fallback_plan(self, payload: GenerateItineraryRequest) -> dict[str, Any]:
        days_count = (payload.end_date - payload.start_date).days + 1
        must_go = payload.must_go[:]
        days: list[dict[str, Any]] = []
        for index in range(days_count):
            current_date = payload.start_date + timedelta(days=index)
            highlight = must_go[index % len(must_go)] if must_go else f"{payload.destination}经典景点"
            relaxed = payload.pace in {"relaxed", "轻松"} or any("老人" in item or "小孩" in item for item in payload.restrictions)
            items = [
                {
                    "title": "酒店/住处出发",
                    "type": "transport",
                    "start_time": "09:00:00" if relaxed else "08:30:00",
                    "end_time": "09:30:00",
                    "estimated_duration": 30,
                    "estimated_cost": 30,
                    "notes": "出发前确认天气、证件、预约和交通时间。",
                    "tags": ["提醒"],
                },
                {
                    "title": highlight,
                    "type": "attraction",
                    "start_time": "10:00:00",
                    "end_time": "12:00:00",
                    "estimated_duration": 120,
                    "estimated_cost": 80,
                    "notes": "用高德地图校验营业时间和实时路线。",
                    "tags": payload.preferences[:3],
                },
                {
                    "title": f"{payload.destination}本地特色午餐",
                    "type": "restaurant",
                    "start_time": "12:30:00",
                    "end_time": "13:30:00",
                    "estimated_duration": 60,
                    "estimated_cost": 90 * payload.traveler_count,
                    "notes": payload.food_preference or "优先选择评价稳定、排队可控的餐厅。",
                    "tags": ["美食"],
                },
                {
                    "title": f"{payload.destination}轻松散步/拍照路线",
                    "type": "photo_spot",
                    "start_time": "15:00:00",
                    "end_time": "17:00:00",
                    "estimated_duration": 120,
                    "estimated_cost": 30,
                    "notes": "根据体力可替换为咖啡馆或室内场馆。",
                    "tags": ["拍照", "低强度"],
                },
                {
                    "title": f"{payload.destination}晚餐与回酒店",
                    "type": "restaurant",
                    "start_time": "18:00:00",
                    "end_time": "20:00:00",
                    "estimated_duration": 120,
                    "estimated_cost": 120 * payload.traveler_count,
                    "notes": "预算守护模式下可改为人均 60 元以内餐厅。",
                    "tags": ["餐饮"],
                },
            ]
            days.append(
                {
                    "date": current_date,
                    "day_index": index + 1,
                    "summary": f"{payload.destination}第 {index + 1} 天：核心景点 + 美食 + 低强度路线",
                    "estimated_cost": sum(item["estimated_cost"] for item in items),
                    "estimated_distance": 8 if relaxed else 12,
                    "notes": "该方案由本地规划器生成，建议接入 Kimi 和高德后进一步校验。",
                    "items": items,
                }
            )
        return {
            "trip_title": f"{payload.destination}{days_count}日旅行计划",
            "days": days,
            "assumptions": ["未配置 Kimi 或模型未返回有效 JSON 时，使用本地规则生成初版计划。"],
            "alternatives": {
                "rainy_day": "把户外景点替换为博物馆、商场、展览和咖啡馆。",
                "low_budget": "减少打车和高价餐厅，增加免费景点。",
                "relaxed": "每日保留 1-2 个核心地点，中间安排休息。",
                "compact": "压缩用餐与休息时间，增加同区域景点串联。",
            },
        }

    def _fallback_chat(self, message: str) -> str:
        if "轻松" in message or "太赶" in message:
            return "可以把当天减少到 2 个核心地点，中午后安排 60-90 分钟休息，并把跨城区移动改成同区域路线。"
        if "下雨" in message:
            return "建议切换雨天方案：优先室内场馆、商场、咖啡馆和交通方便的餐厅，减少户外步行。"
        if "预算" in message or "省钱" in message:
            return "建议开启预算守护：下一餐控制在人均 60 元以内，市内交通优先地铁，保留免费或低门票景点。"
        return "我可以根据你的偏好、预算、天气、当前位置和体力状态继续调整行程。"

    def _suggested_actions(self, message: str) -> list[str]:
        actions = []
        if "轻松" in message or "太赶" in message:
            actions.append("生成轻松版行程")
        if "预算" in message or "省钱" in message:
            actions.append("运行预算守护分析")
        if "下雨" in message:
            actions.append("切换雨天方案")
        return actions


def _parse_number(value: str) -> int | None:
    if value.isdigit():
        return int(value)
    mapping = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    if value in mapping:
        return mapping[value]
    return None
