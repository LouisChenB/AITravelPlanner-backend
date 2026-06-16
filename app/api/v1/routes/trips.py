from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.security import CurrentUser
from app.dependencies import get_current_user, get_db
from app.infrastructure.database import Database
from app.schemas.trips import (
    Trip,
    TripCreate,
    TripStatus,
    TripUpdate,
    TripVersion,
    TripWorkspaceResponse,
    VersionCompareResponse,
)
from app.services.trips import TripService
from app.services.workspace import WorkspaceService

router = APIRouter()


@router.get("", response_model=list[Trip])
async def list_trips(
    destination: str | None = None,
    status: TripStatus | None = None,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[Trip]:
    return await TripService(db).list_trips(user, destination=destination, status=status)


@router.post("", response_model=Trip)
async def create_trip(
    payload: TripCreate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Trip:
    return await TripService(db).create_trip(user, payload)


@router.get("/{trip_id}", response_model=Trip)
async def get_trip(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Trip:
    return await TripService(db).get_trip(user, trip_id)


@router.get("/{trip_id}/workspace", response_model=TripWorkspaceResponse)
async def get_trip_workspace(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> TripWorkspaceResponse:
    return await WorkspaceService(db).get_workspace(user, trip_id)


@router.patch("/{trip_id}", response_model=Trip)
async def update_trip(
    trip_id: str,
    payload: TripUpdate,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Trip:
    return await TripService(db).update_trip(user, trip_id, payload)


@router.delete("/{trip_id}")
async def archive_trip(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> dict:
    return await TripService(db).archive_trip(user, trip_id)


@router.post("/{trip_id}/duplicate", response_model=Trip)
async def duplicate_trip(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Trip:
    return await TripService(db).duplicate_trip(user, trip_id)


@router.get("/{trip_id}/versions", response_model=list[TripVersion])
async def list_versions(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[TripVersion]:
    return await TripService(db).list_versions(user, trip_id)


@router.get("/{trip_id}/versions/compare", response_model=VersionCompareResponse)
async def compare_versions(
    trip_id: str,
    from_version: int = Query(gt=0),
    to_version: int = Query(gt=0),
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> VersionCompareResponse:
    return await TripService(db).compare_versions(user, trip_id, from_version, to_version)
