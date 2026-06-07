from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import Field

from app.schemas.common import APIModel, TimestampedModel


class ExpenseCategory(StrEnum):
    transport = "transport"
    accommodation = "accommodation"
    food = "food"
    ticket = "ticket"
    shopping = "shopping"
    other = "other"


class SplitRule(StrEnum):
    equal = "equal"
    by_ratio = "by_ratio"
    fixed = "fixed"
    paid_by_one = "paid_by_one"


class ExpenseCreate(APIModel):
    amount: float = Field(gt=0)
    currency: str = "CNY"
    category: ExpenseCategory = ExpenseCategory.other
    paid_by: str | None = None
    participants: list[str] = []
    split_rule: SplitRule = SplitRule.equal
    split_detail: dict | None = None
    occurred_at: datetime | None = None
    note: str | None = None
    source: str = "manual"


class ExpenseUpdate(APIModel):
    amount: float | None = Field(default=None, gt=0)
    currency: str | None = None
    category: ExpenseCategory | None = None
    paid_by: str | None = None
    participants: list[str] | None = None
    split_rule: SplitRule | None = None
    split_detail: dict | None = None
    occurred_at: datetime | None = None
    note: str | None = None
    source: str | None = None


class Expense(TimestampedModel, ExpenseCreate):
    trip_id: str
    user_id: str


class VoiceExpenseRequest(APIModel):
    transcript: str | None = Field(default=None, description="已转写的语音文本，可直接用于文字记账")
    audio_base64: str | None = Field(default=None, description="16k PCM 音频 Base64，后端调用科大讯飞识别")
    audio_format: str = "audio/L16;rate=16000"
    audio_encoding: str = "raw"
    occurred_at: datetime | None = None


class BudgetCategoryAnalysis(APIModel):
    category: ExpenseCategory
    budget: float
    actual: float
    remaining: float
    used_ratio: float


class BudgetAnalysisResponse(APIModel):
    trip_id: str
    total_budget: float
    actual_total: float
    remaining_total: float
    used_ratio: float
    over_budget: bool
    categories: list[BudgetCategoryAnalysis]
    suggestions: list[str]


class MemberSettlement(APIModel):
    member_id: str
    paid: float
    should_pay: float
    balance: float


class SplitSummaryResponse(APIModel):
    trip_id: str
    settlements: list[MemberSettlement]
