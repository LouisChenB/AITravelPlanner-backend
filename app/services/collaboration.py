from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import uuid4

from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.collaboration import (
    CollaboratorInvite,
    CollaboratorUpdate,
    CommentCreate,
    ShareLink,
    ShareLinkCreate,
    SyncEvent,
    SyncEventCreate,
    TripCollaborator,
    TripComment,
)
from app.schemas.common import PermissionLevel
from app.services.trips import TripService

audit_logger = logging.getLogger("audit.collaboration")


class CollaborationService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.trips = TripService(db)

    async def list_collaborators(self, user: CurrentUser, trip_id: str) -> list[TripCollaborator]:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        rows = await self.db.select("trip_collaborators", {"trip_id": trip_id}, order_by="created_at.asc")
        return [TripCollaborator(**row) for row in rows]

    async def invite(self, user: CurrentUser, trip_id: str, payload: CollaboratorInvite) -> TripCollaborator:
        await self.trips.get_trip(user, trip_id, PermissionLevel.admin)
        row = await self.db.insert(
            "trip_collaborators",
            {
                "trip_id": trip_id,
                "user_id": payload.user_id,
                "role": payload.role.value,
                "permission": payload.permission.value,
                "invited_at": datetime.now(UTC).isoformat(),
            },
        )
        audit_logger.info(
            "Collaborator invited",
            extra={
                "event": "collaboration.invite",
                "trip_id": trip_id,
                "actor_user_id": user.id,
                "target_user_id": payload.user_id,
                "permission": payload.permission.value,
            },
        )
        return TripCollaborator(**row)

    async def update_collaborator(
        self, user: CurrentUser, collaborator_id: str, payload: CollaboratorUpdate
    ) -> TripCollaborator:
        collaborator = await self._get_collaborator(collaborator_id)
        await self.trips.get_trip(user, collaborator["trip_id"], PermissionLevel.admin)
        rows = await self.db.update(
            "trip_collaborators",
            {"id": collaborator_id},
            payload.model_dump(mode="json", exclude_unset=True),
        )
        audit_logger.info(
            "Collaborator updated",
            extra={
                "event": "collaboration.update",
                "trip_id": collaborator["trip_id"],
                "actor_user_id": user.id,
                "target_user_id": collaborator.get("user_id"),
                "collaborator_id": collaborator_id,
            },
        )
        return TripCollaborator(**rows[0])

    async def delete_collaborator(self, user: CurrentUser, collaborator_id: str) -> dict:
        collaborator = await self._get_collaborator(collaborator_id)
        await self.trips.get_trip(user, collaborator["trip_id"], PermissionLevel.admin)
        await self.db.delete("trip_collaborators", {"id": collaborator_id})
        audit_logger.info(
            "Collaborator removed",
            extra={
                "event": "collaboration.delete",
                "trip_id": collaborator["trip_id"],
                "actor_user_id": user.id,
                "target_user_id": collaborator.get("user_id"),
                "collaborator_id": collaborator_id,
            },
        )
        return {"message": "已移除协作者"}

    async def list_comments(self, user: CurrentUser, trip_id: str) -> list[TripComment]:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        rows = await self.db.select("trip_comments", {"trip_id": trip_id}, order_by="created_at.asc")
        return [TripComment(**row) for row in rows]

    async def create_comment(self, user: CurrentUser, trip_id: str, payload: CommentCreate) -> TripComment:
        await self.trips.get_trip(user, trip_id, PermissionLevel.comment)
        row = await self.db.insert(
            "trip_comments",
            {"trip_id": trip_id, "user_id": user.id, **payload.model_dump(mode="json")},
        )
        return TripComment(**row)

    async def create_share_link(self, user: CurrentUser, trip_id: str, payload: ShareLinkCreate) -> ShareLink:
        await self.trips.get_trip(user, trip_id, PermissionLevel.admin)
        row = await self.db.insert(
            "share_links",
            {
                "trip_id": trip_id,
                "created_by": user.id,
                "token": str(uuid4()),
                **payload.model_dump(mode="json"),
            },
        )
        audit_logger.info(
            "Share link created",
            extra={
                "event": "collaboration.share_link_created",
                "trip_id": trip_id,
                "actor_user_id": user.id,
                "permission": payload.permission.value,
                "expires_at": payload.expires_at,
            },
        )
        return ShareLink(**row)

    async def list_share_links(self, user: CurrentUser, trip_id: str) -> list[ShareLink]:
        await self.trips.get_trip(user, trip_id, PermissionLevel.admin)
        rows = await self.db.select("share_links", {"trip_id": trip_id}, order_by="created_at.desc")
        return [ShareLink(**row) for row in rows]

    async def record_sync_event(self, user: CurrentUser, trip_id: str, payload: SyncEventCreate) -> SyncEvent:
        await self.trips.get_trip(user, trip_id, PermissionLevel.edit)
        row = await self.db.insert(
            "sync_events",
            {"trip_id": trip_id, "user_id": user.id, **payload.model_dump(mode="json")},
        )
        return SyncEvent(**row)

    async def list_sync_events(self, user: CurrentUser, trip_id: str, since_id: str | None = None) -> list[SyncEvent]:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        rows = await self.db.select("sync_events", {"trip_id": trip_id}, order_by="created_at.asc")
        if since_id:
            found = False
            filtered = []
            for row in rows:
                if found:
                    filtered.append(row)
                if row["id"] == since_id:
                    found = True
            rows = filtered
        return [SyncEvent(**row) for row in rows]

    async def _get_collaborator(self, collaborator_id: str) -> dict:
        collaborator = await self.db.get("trip_collaborators", {"id": collaborator_id})
        if not collaborator:
            raise NotFoundError("协作者")
        return collaborator
