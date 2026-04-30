from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser
from app.dependencies import get_current_user, get_db
from app.infrastructure.database import Database
from app.schemas.exports import ExportJob, ExportRequest
from app.services.exports import ExportService

router = APIRouter()


@router.post("/trips/{trip_id}/exports", response_model=ExportJob)
async def create_export(
    trip_id: str,
    payload: ExportRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ExportJob:
    return await ExportService(db, settings).create_export(user, trip_id, payload)


@router.get("/exports/{export_id}", response_model=ExportJob)
async def get_export(
    export_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ExportJob:
    return await ExportService(db, settings).get_export(user, export_id)
