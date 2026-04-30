from __future__ import annotations

from datetime import date

import pytest

from app.core.config import Settings
from app.core.security import CurrentUser
from app.infrastructure.database import MemoryDatabase
from app.schemas.agent import GenerateItineraryRequest, TravelRequirementInput
from app.services.agent import AgentService


@pytest.mark.asyncio
async def test_fallback_parse_requirement() -> None:
    service = AgentService(MemoryDatabase(), Settings(dev_auth_enabled=True))
    user = CurrentUser(id="user-1", email="demo@example.com")

    result = await service.parse_requirement(
        user,
        TravelRequirementInput(text="我想去成都玩四天，两个人，预算五千，想吃火锅，节奏不要太赶"),
    )

    assert result.destination == "成都"
    assert result.days == 4
    assert "火锅" in result.preferences


@pytest.mark.asyncio
async def test_fallback_generate_itinerary_persists_days() -> None:
    db = MemoryDatabase()
    service = AgentService(db, Settings(dev_auth_enabled=True))
    user = CurrentUser(id="user-1", email="demo@example.com")

    result = await service.generate_itinerary(
        user,
        GenerateItineraryRequest(
            destination="成都",
            departure_city="上海",
            start_date=date(2026, 5, 1),
            end_date=date(2026, 5, 2),
            traveler_count=2,
            budget_total=3000,
            preferences=["美食"],
            pace="relaxed",
        ),
    )

    assert result.trip.destination == "成都"
    assert len(result.itinerary["days"]) == 2
    assert result.budget["total"] >= 3000
