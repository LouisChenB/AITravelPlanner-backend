from __future__ import annotations

import re
from collections import defaultdict
from datetime import UTC, datetime

from app.core.config import Settings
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
    ReceiptExpenseResponse,
    SplitRule,
    SplitSummaryResponse,
    VoiceExpenseRequest,
)
from app.services.budget import BudgetService
from app.services.external import SpeechClient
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

    async def list_expenses(self, user: CurrentUser, trip_id: str) -> list[Expense]:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        rows = await self.db.select("expenses", {"trip_id": trip_id}, order_by="occurred_at.desc")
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
            transcript = await self.speech.transcribe_base64(payload.audio_base64)
        if not transcript:
            raise ValueError("需要 transcript 或 audio_base64")
        parsed = self._parse_expense_text(transcript)
        expense = ExpenseCreate(
            amount=parsed["amount"],
            category=parsed["category"],
            note=transcript,
            source="voice",
            occurred_at=payload.occurred_at,
        )
        return await self.create_expense(user, trip_id, expense)

    async def create_from_receipt(
        self, user: CurrentUser, trip_id: str, filename: str, content: bytes
    ) -> ReceiptExpenseResponse:
        del content
        extracted = {
            "merchant": filename.rsplit(".", 1)[0],
            "amount": 1.0,
            "category": ExpenseCategory.other.value,
            "confidence": 0.2,
            "note": "未接入 OCR 时使用占位金额，请用户确认后修改。",
        }
        expense = await self.create_expense(
            user,
            trip_id,
            ExpenseCreate(
                amount=extracted["amount"],
                category=ExpenseCategory.other,
                note=extracted["note"],
                source="receipt",
            ),
        )
        return ReceiptExpenseResponse(expense=expense, extracted=extracted)

    async def analyze_budget(self, user: CurrentUser, trip_id: str) -> BudgetAnalysisResponse:
        trip = await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        itinerary = await self.itinerary.get_itinerary(user, trip_id)
        expenses = await self.list_expenses(user, trip_id)
        return self.budget.analyze(trip, expenses, itinerary)

    async def split_summary(self, user: CurrentUser, trip_id: str) -> SplitSummaryResponse:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        expenses = await self.list_expenses(user, trip_id)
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

    def _parse_expense_text(self, text: str) -> dict:
        amount_match = re.search(r"(\d+(?:\.\d+)?)", text)
        if not amount_match:
            raise ValueError("未从语音文本中识别到金额")
        category = ExpenseCategory.other
        category_keywords = {
            ExpenseCategory.food: ["饭", "餐", "火锅", "咖啡", "奶茶", "午饭", "晚饭", "早餐"],
            ExpenseCategory.transport: ["打车", "地铁", "公交", "车票", "机票", "高铁", "油费", "停车"],
            ExpenseCategory.accommodation: ["酒店", "民宿", "住宿"],
            ExpenseCategory.ticket: ["门票", "票", "演出"],
            ExpenseCategory.shopping: ["买", "购物", "纪念品"],
        }
        for candidate, words in category_keywords.items():
            if any(word in text for word in words):
                category = candidate
                break
        return {"amount": float(amount_match.group(1)), "category": category}
