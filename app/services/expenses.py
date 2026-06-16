from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.common import PermissionLevel
from app.schemas.expenses import (
    BudgetAnalysisResponse,
    Expense,
    ExpenseCategory,
    ExpenseCreate,
    ExpenseUpdate,
    MemberSettlement,
    SplitRule,
    SplitSummaryResponse,
    VoiceExpenseRequest,
)
from app.services.budget import BudgetService
from app.services.external import KimiClient, SpeechClient
from app.services.itinerary import ItineraryService
from app.services.trips import TripService


class ExpenseService:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.trips = TripService(db)
        self.itinerary = ItineraryService(db)
        self.budget = BudgetService()
        self.speech = SpeechClient(settings)
        self.kimi = KimiClient(settings)

    async def list_expenses(self, user: CurrentUser, trip_id: str) -> list[Expense]:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        return await self.list_trip_expenses(self.db, trip_id)

    @staticmethod
    async def list_trip_expenses(db: Database, trip_id: str) -> list[Expense]:
        rows = await db.select("expenses", {"trip_id": trip_id}, order_by="occurred_at.desc")
        return [Expense(**row) for row in rows]

    async def create_expense(self, user: CurrentUser, trip_id: str, payload: ExpenseCreate) -> Expense:
        await self.trips.get_trip(user, trip_id, PermissionLevel.expense)
        data = payload.model_dump(mode="json")
        data.setdefault("paid_by", user.id)
        if not data.get("participants"):
            data["participants"] = [user.id]
        data["occurred_at"] = data.get("occurred_at") or datetime.now(UTC).isoformat()
        row = await self.db.insert("expenses", {"trip_id": trip_id, "user_id": user.id, **data})
        return Expense(**row)

    async def update_expense(self, user: CurrentUser, expense_id: str, payload: ExpenseUpdate) -> Expense:
        expense = await self._get_expense(expense_id)
        await self.trips.get_trip(user, expense["trip_id"], PermissionLevel.expense)
        rows = await self.db.update(
            "expenses",
            {"id": expense_id},
            payload.model_dump(mode="json", exclude_unset=True),
        )
        return Expense(**rows[0])

    async def delete_expense(self, user: CurrentUser, expense_id: str) -> dict:
        expense = await self._get_expense(expense_id)
        await self.trips.get_trip(user, expense["trip_id"], PermissionLevel.expense)
        await self.db.delete("expenses", {"id": expense_id})
        return {"message": "已删除费用记录"}

    async def create_from_voice(self, user: CurrentUser, trip_id: str, payload: VoiceExpenseRequest) -> Expense:
        transcript = payload.transcript
        if not transcript and payload.audio_base64:
            transcript = await self.speech.transcribe_base64(
                payload.audio_base64,
                audio_format=payload.audio_format,
                encoding=payload.audio_encoding,
            )
        if not transcript:
            raise ValueError("需要 transcript 或 audio_base64")
        parsed = await self._parse_expense_text(transcript)
        expense = ExpenseCreate(
            amount=parsed["amount"],
            category=parsed["category"],
            note=transcript,
            source="voice",
            occurred_at=payload.occurred_at,
        )
        return await self.create_expense(user, trip_id, expense)

    async def analyze_budget(self, user: CurrentUser, trip_id: str) -> BudgetAnalysisResponse:
        trip = await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        itinerary = await self.itinerary.get_trip_itinerary(trip_id)
        expenses = await self.list_trip_expenses(self.db, trip_id)
        return self.budget.analyze(trip, expenses, itinerary)

    async def split_summary(self, user: CurrentUser, trip_id: str) -> SplitSummaryResponse:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        expenses = await self.list_trip_expenses(self.db, trip_id)
        paid: dict[str, float] = defaultdict(float)
        should_pay: dict[str, float] = defaultdict(float)
        for expense in expenses:
            payer = expense.paid_by or expense.user_id
            paid[payer] += expense.amount
            participants = expense.participants or [payer]
            if expense.split_rule == SplitRule.equal:
                share = expense.amount / len(participants)
                for participant in participants:
                    should_pay[participant] += share
            elif expense.split_rule == SplitRule.paid_by_one:
                should_pay[payer] += expense.amount
            else:
                for participant in participants:
                    should_pay[participant] += expense.amount / len(participants)
        members = sorted(set(paid) | set(should_pay))
        return SplitSummaryResponse(
            trip_id=trip_id,
            settlements=[
                MemberSettlement(
                    member_id=member,
                    paid=round(paid[member], 2),
                    should_pay=round(should_pay[member], 2),
                    balance=round(paid[member] - should_pay[member], 2),
                )
                for member in members
            ],
        )

    async def _get_expense(self, expense_id: str) -> dict:
        expense = await self.db.get("expenses", {"id": expense_id})
        if not expense:
            raise ValueError("费用记录不存在")
        return expense

    async def _parse_expense_text(self, text: str) -> dict[str, Any]:
        data = await self.kimi.chat_json(
            "你是旅行记账结构化解析器，只能根据用户文本提取费用事实。",
            f"""
语音文本：{text}

请返回 JSON：
{{
  "amount": 168.0,
  "currency": "CNY",
  "category": "transport|accommodation|food|ticket|shopping|other"
}}
如果文本中没有明确金额，返回 {{"amount": null, "category": "other"}}。
""",
        )
        if not data:
            raise ExternalServiceError("Kimi", "未配置或未返回有效语音记账解析结果")
        try:
            amount = float(data.get("amount"))
        except (TypeError, ValueError) as exc:
            raise ExternalServiceError("Kimi", "语音记账解析结果缺少有效金额") from exc
        if amount <= 0:
            raise ExternalServiceError("Kimi", "语音记账解析结果金额必须大于 0")
        return {"amount": amount, "category": _safe_expense_category(data.get("category"))}


def _safe_expense_category(value: Any) -> ExpenseCategory:
    try:
        return ExpenseCategory(str(value or ExpenseCategory.other.value))
    except ValueError:
        return ExpenseCategory.other
