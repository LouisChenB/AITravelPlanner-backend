from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser
from app.dependencies import get_current_user, get_db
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
from app.services.agent import AgentService

router = APIRouter()


@router.post("/parse-requirement", response_model=ParsedTravelRequirement)
async def parse_requirement(
    payload: TravelRequirementInput,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ParsedTravelRequirement:
    return await AgentService(db, settings).parse_requirement(user, payload)


@router.post("/generate-itinerary", response_model=GeneratedItineraryResponse)
async def generate_itinerary(
    payload: GenerateItineraryRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GeneratedItineraryResponse:
    return await AgentService(db, settings).generate_itinerary(user, payload)


@router.post("/chat", response_model=AgentChatResponse)
async def chat(
    payload: AgentChatRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AgentChatResponse:
    return await AgentService(db, settings).chat(user, payload)


@router.post("/dynamic-adjust", response_model=DynamicAdjustResponse)
async def dynamic_adjust(
    payload: DynamicAdjustRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DynamicAdjustResponse:
    return await AgentService(db, settings).dynamic_adjust(user, payload)


@router.post("/budget-guardian", response_model=BudgetAnalysisResponse)
async def budget_guardian(
    payload: BudgetGuardianRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BudgetAnalysisResponse:
    return await AgentService(db, settings).budget_guardian(user, payload)
