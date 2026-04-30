from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import Field

from app.schemas.common import APIModel, PermissionLevel, TimestampedModel


class CollaboratorRole(StrEnum):
    member = "member"
    manager = "manager"
    owner = "owner"


class CollaboratorInvite(APIModel):
    user_id: str | None = None
    email: str | None = None
    phone: str | None = None
    role: CollaboratorRole = CollaboratorRole.member
    permission: PermissionLevel = PermissionLevel.view


class CollaboratorUpdate(APIModel):
    role: CollaboratorRole | None = None
    permission: PermissionLevel | None = None
    accepted_at: datetime | None = None


class TripCollaborator(TimestampedModel):
    trip_id: str
    user_id: str | None = None
    email: str | None = None
    phone: str | None = None
    role: CollaboratorRole
    permission: PermissionLevel
    invited_at: datetime | None = None
    accepted_at: datetime | None = None


class CommentCreate(APIModel):
    body: str = Field(min_length=1, max_length=2000)
    target_type: str | None = Field(default=None, examples=["trip", "day", "item", "expense"])
    target_id: str | None = None


class TripComment(TimestampedModel, CommentCreate):
    trip_id: str
    user_id: str


class ShareLinkCreate(APIModel):
    permission: PermissionLevel = PermissionLevel.view
    expires_at: datetime | None = None


class ShareLink(TimestampedModel):
    trip_id: str
    token: str
    permission: PermissionLevel
    expires_at: datetime | None = None
    created_by: str


class SyncEventCreate(APIModel):
    entity_type: str
    entity_id: str
    operation: str = Field(pattern="^(create|update|delete)$")
    payload: dict
    client_event_id: str | None = None


class SyncEvent(TimestampedModel, SyncEventCreate):
    trip_id: str
    user_id: str
