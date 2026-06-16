from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.security import CurrentUser
from app.dependencies import get_current_user, get_db
from app.infrastructure.database import Database
from app.schemas.users import (
    AgentMemory,
    AgentMemoryCreate,
    AgentMemoryUpdate,
    TravelCompanion,
    TravelCompanionCreate,
    TravelCompanionUpdate,
    UserBootstrapResponse,
    UserProfile,
    UserProfileUpdate,
)
from app.services.users import UserService

router = APIRouter()


@router.get("/bootstrap", response_model=UserBootstrapResponse)
async def get_bootstrap(
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> UserBootstrapResponse:
    return await UserService(db).get_bootstrap(user)


@router.get("/profile", response_model=UserProfile)
async def get_profile(user: CurrentUser = Depends(get_current_user), db: Database = Depends(get_db)) -> UserProfile:
    return await UserService(db).get_or_create_profile(user)


@router.patch("/profile", response_model=UserProfile)
async def update_profile(
    payload: UserProfileUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> UserProfile:
    return await UserService(db).update_profile(user, payload)


@router.get("/companions", response_model=list[TravelCompanion])
async def list_companions(
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[TravelCompanion]:
    return await UserService(db).list_companions(user)


@router.post("/companions", response_model=TravelCompanion)
async def create_companion(
    payload: TravelCompanionCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> TravelCompanion:
    return await UserService(db).create_companion(user, payload)


@router.patch("/companions/{companion_id}", response_model=TravelCompanion)
async def update_companion(
    companion_id: str,
    payload: TravelCompanionUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> TravelCompanion:
    return await UserService(db).update_companion(user, companion_id, payload)


@router.delete("/companions/{companion_id}")
async def delete_companion(
    companion_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> dict:
    return await UserService(db).delete_companion(user, companion_id)


@router.get("/memories", response_model=list[AgentMemory])
async def list_memories(
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[AgentMemory]:
    return await UserService(db).list_memories(user)


@router.post("/memories", response_model=AgentMemory)
async def create_memory(
    payload: AgentMemoryCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> AgentMemory:
    return await UserService(db).create_memory(user, payload)


@router.patch("/memories/{memory_id}", response_model=AgentMemory)
async def update_memory(
    memory_id: str,
    payload: AgentMemoryUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> AgentMemory:
    return await UserService(db).update_memory(user, memory_id, payload)


@router.delete("/memories/{memory_id}")
async def delete_memory(
    memory_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> dict:
    return await UserService(db).delete_memory(user, memory_id)
