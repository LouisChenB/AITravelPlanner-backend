from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@router.get("/ready")
async def ready(settings: Settings = Depends(get_settings)) -> dict:
    return {
        "status": "ok",
        "supabase_configured": settings.supabase_configured,
        "kimi_configured": settings.kimi_configured,
        "amap_configured": settings.amap_configured,
        "dev_auth_enabled": settings.dev_auth_enabled,
    }
