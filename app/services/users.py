from __future__ import annotations

from app.core.security import CurrentUser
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
from app.services.trips import TripService


class UserService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.trips = TripService(db)

    async def get_bootstrap(self, user: CurrentUser) -> UserBootstrapResponse:
        profile = await self.get_or_create_profile(user)
        memories = await self.list_memories(user)
        trips = await self.trips.list_trips(user)
        return UserBootstrapResponse(profile=profile, memories=memories, trips=trips)

    async def get_or_create_profile(self, user: CurrentUser) -> UserProfile:
        row = await self.db.get("profiles", {"id": user.id})
        if row:
            return UserProfile(**row)
        payload = {
            "id": user.id,
            "nickname": user.nickname or user.username,
            "preferences": [],
            "dietary_restrictions": [],
        }
        row = await self.db.upsert("profiles", payload, "id")
        return UserProfile(**row)

    async def update_profile(self, user: CurrentUser, payload: UserProfileUpdate) -> UserProfile:
        await self.get_or_create_profile(user)
        data = payload.model_dump(mode="json", exclude_unset=True)
        rows = await self.db.update("profiles", {"id": user.id}, data)
        return UserProfile(**rows[0])

    async def list_companions(self, user: CurrentUser) -> list[TravelCompanion]:
        rows = await self.db.select("travel_companions", {"user_id": user.id}, order_by="created_at.desc")
        return [TravelCompanion(**row) for row in rows]

    async def create_companion(
        self, user: CurrentUser, payload: TravelCompanionCreate
    ) -> TravelCompanion:
        row = await self.db.insert(
            "travel_companions",
            {"user_id": user.id, **payload.model_dump(mode="json")},
        )
        return TravelCompanion(**row)

    async def update_companion(
        self, user: CurrentUser, companion_id: str, payload: TravelCompanionUpdate
    ) -> TravelCompanion:
        rows = await self.db.update(
            "travel_companions",
            {"id": companion_id, "user_id": user.id},
            payload.model_dump(mode="json", exclude_unset=True),
        )
        if not rows:
            raise ValueError("同行人不存在")
        return TravelCompanion(**rows[0])

    async def delete_companion(self, user: CurrentUser, companion_id: str) -> dict:
        await self.db.delete("travel_companions", {"id": companion_id, "user_id": user.id})
        return {"message": "已删除同行人"}

    async def list_memories(self, user: CurrentUser) -> list[AgentMemory]:
        rows = await self.db.select("agent_memories", {"user_id": user.id}, order_by="updated_at.desc")
        return [AgentMemory(**row) for row in rows]

    async def create_memory(self, user: CurrentUser, payload: AgentMemoryCreate) -> AgentMemory:
        row = await self.db.insert("agent_memories", {"user_id": user.id, **payload.model_dump(mode="json")})
        return AgentMemory(**row)

    async def update_memory(
        self, user: CurrentUser, memory_id: str, payload: AgentMemoryUpdate
    ) -> AgentMemory:
        rows = await self.db.update(
            "agent_memories",
            {"id": memory_id, "user_id": user.id},
            payload.model_dump(mode="json", exclude_unset=True),
        )
        if not rows:
            raise ValueError("AI 记忆不存在")
        return AgentMemory(**rows[0])

    async def delete_memory(self, user: CurrentUser, memory_id: str) -> dict:
        await self.db.delete("agent_memories", {"id": memory_id, "user_id": user.id})
        return {"message": "已删除 AI 记忆"}
