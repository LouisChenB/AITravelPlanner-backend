from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser
from app.dependencies import get_current_user, get_db
from app.infrastructure.database import Database
from app.schemas.expenses import (
    BudgetAnalysisResponse,
    Expense,
    ExpenseCreate,
    ExpenseUpdate,
    ReceiptExpenseResponse,
    SplitSummaryResponse,
    VoiceExpenseRequest,
)
from app.services.expenses import ExpenseService

router = APIRouter()


@router.get("/trips/{trip_id}/expenses", response_model=list[Expense])
async def list_expenses(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[Expense]:
    return await ExpenseService(db, settings).list_expenses(user, trip_id)


@router.post("/trips/{trip_id}/expenses", response_model=Expense)
async def create_expense(
    trip_id: str,
    payload: ExpenseCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Expense:
    return await ExpenseService(db, settings).create_expense(user, trip_id, payload)


@router.patch("/expenses/{expense_id}", response_model=Expense)
async def update_expense(
    expense_id: str,
    payload: ExpenseUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Expense:
    return await ExpenseService(db, settings).update_expense(user, expense_id, payload)


@router.delete("/expenses/{expense_id}")
async def delete_expense(
    expense_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await ExpenseService(db, settings).delete_expense(user, expense_id)


@router.post("/trips/{trip_id}/expenses/voice", response_model=Expense)
async def create_voice_expense(
    trip_id: str,
    payload: VoiceExpenseRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Expense:
    return await ExpenseService(db, settings).create_from_voice(user, trip_id, payload)


@router.post("/trips/{trip_id}/expenses/receipt", response_model=ReceiptExpenseResponse)
async def create_receipt_expense(
    trip_id: str,
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ReceiptExpenseResponse:
    content = await file.read()
    return await ExpenseService(db, settings).create_from_receipt(user, trip_id, file.filename or "receipt", content)


@router.get("/trips/{trip_id}/expenses/analysis", response_model=BudgetAnalysisResponse)
async def analyze_budget(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BudgetAnalysisResponse:
    return await ExpenseService(db, settings).analyze_budget(user, trip_id)


@router.get("/trips/{trip_id}/expenses/splits", response_model=SplitSummaryResponse)
async def split_summary(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SplitSummaryResponse:
    return await ExpenseService(db, settings).split_summary(user, trip_id)
