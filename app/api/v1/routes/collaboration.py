from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.security import CurrentUser
from app.dependencies import get_current_user, get_db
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
from app.services.collaboration import CollaborationService

router = APIRouter()


@router.get("/trips/{trip_id}/collaborators", response_model=list[TripCollaborator])
async def list_collaborators(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[TripCollaborator]:
    return await CollaborationService(db).list_collaborators(user, trip_id)


@router.post("/trips/{trip_id}/collaborators", response_model=TripCollaborator)
async def invite_collaborator(
    trip_id: str,
    payload: CollaboratorInvite,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> TripCollaborator:
    return await CollaborationService(db).invite(user, trip_id, payload)


@router.patch("/collaborators/{collaborator_id}", response_model=TripCollaborator)
async def update_collaborator(
    collaborator_id: str,
    payload: CollaboratorUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> TripCollaborator:
    return await CollaborationService(db).update_collaborator(user, collaborator_id, payload)


@router.delete("/collaborators/{collaborator_id}")
async def delete_collaborator(
    collaborator_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> dict:
    return await CollaborationService(db).delete_collaborator(user, collaborator_id)


@router.get("/trips/{trip_id}/comments", response_model=list[TripComment])
async def list_comments(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[TripComment]:
    return await CollaborationService(db).list_comments(user, trip_id)


@router.post("/trips/{trip_id}/comments", response_model=TripComment)
async def create_comment(
    trip_id: str,
    payload: CommentCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> TripComment:
    return await CollaborationService(db).create_comment(user, trip_id, payload)


@router.get("/trips/{trip_id}/share-links", response_model=list[ShareLink])
async def list_share_links(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[ShareLink]:
    return await CollaborationService(db).list_share_links(user, trip_id)


@router.post("/trips/{trip_id}/share-links", response_model=ShareLink)
async def create_share_link(
    trip_id: str,
    payload: ShareLinkCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ShareLink:
    return await CollaborationService(db).create_share_link(user, trip_id, payload)


@router.get("/trips/{trip_id}/sync-events", response_model=list[SyncEvent])
async def list_sync_events(
    trip_id: str,
    since_id: str | None = None,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[SyncEvent]:
    return await CollaborationService(db).list_sync_events(user, trip_id, since_id)


@router.post("/trips/{trip_id}/sync-events", response_model=SyncEvent)
async def record_sync_event(
    trip_id: str,
    payload: SyncEventCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> SyncEvent:
    return await CollaborationService(db).record_sync_event(user, trip_id, payload)
