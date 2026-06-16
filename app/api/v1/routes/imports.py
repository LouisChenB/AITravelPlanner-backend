from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser
from app.dependencies import get_current_user, get_db
from app.infrastructure.database import Database
from app.schemas.imports import (
    ImportedContent,
    ImportParseResponse,
    ImportTextRequest,
    ImportUrlRequest,
    MergeImportedContentPreviewRequest,
    MergeImportedContentRequest,
)
from app.services.imports import ImportService

router = APIRouter()


@router.post("/trips/{trip_id}/imports/text", response_model=ImportParseResponse)
async def import_text(
    trip_id: str,
    payload: ImportTextRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImportParseResponse:
    return await ImportService(db, settings).parse_text(user, trip_id, payload)


@router.post("/trips/{trip_id}/imports/url", response_model=ImportParseResponse)
async def import_url(
    trip_id: str,
    payload: ImportUrlRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImportParseResponse:
    return await ImportService(db, settings).parse_url(user, trip_id, payload)


@router.get("/trips/{trip_id}/imports", response_model=list[ImportedContent])
async def list_imports(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[ImportedContent]:
    return await ImportService(db, settings).list_imports(user, trip_id)


@router.post("/trips/{trip_id}/imports/preview/merge")
async def merge_import_preview(
    trip_id: str,
    payload: MergeImportedContentPreviewRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await ImportService(db, settings).merge_import_preview(user, trip_id, payload)


@router.post("/trips/{trip_id}/imports/{import_id}/merge")
async def merge_import(
    trip_id: str,
    import_id: str,
    payload: MergeImportedContentRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await ImportService(db, settings).merge_import(user, trip_id, import_id, payload)
