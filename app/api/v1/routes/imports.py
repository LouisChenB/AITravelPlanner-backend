from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.config import Settings, get_settings
from app.core.security import CurrentUser
from app.dependencies import get_current_user, get_db
from app.infrastructure.database import Database
from app.schemas.imports import (
    ImportedContent,
    ImportParseResponse,
    ImportPlatform,
    ImportTextRequest,
    ImportUrlRequest,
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
    raw_text = payload.raw_text or f"用户导入链接：{payload.source_url}。平台可能限制抓取，请前端补充正文或截图。"
    text_payload = ImportTextRequest(
        platform=payload.platform,
        source_url=payload.source_url,
        raw_text=raw_text,
        user_instruction=payload.user_instruction,
    )
    return await ImportService(db, settings).parse_text(user, trip_id, text_payload)


@router.post("/trips/{trip_id}/imports/screenshot", response_model=ImportParseResponse)
async def import_screenshot(
    trip_id: str,
    file: UploadFile = File(...),
    platform: ImportPlatform = ImportPlatform.xiaohongshu,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImportParseResponse:
    await file.read()
    payload = ImportTextRequest(
        platform=platform,
        raw_text=f"用户上传攻略截图：{file.filename or 'screenshot'}。当前后端未启用 OCR，请前端传入识别文本以提高准确率。",
        user_instruction="截图导入占位记录",
    )
    return await ImportService(db, settings).parse_text(user, trip_id, payload)


@router.get("/trips/{trip_id}/imports", response_model=list[ImportedContent])
async def list_imports(
    trip_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[ImportedContent]:
    return await ImportService(db, settings).list_imports(user, trip_id)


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
