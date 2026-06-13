from __future__ import annotations

from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalServiceError
from app.core.security import CurrentUser
from app.dependencies import get_current_user
from app.schemas.maps import GeocodeResponse, PlaceSearchResponse, RouteResponse, WeatherResponse
from app.services.maps import MapService

router = APIRouter()


@router.get("/places/search", response_model=PlaceSearchResponse)
async def search_places(
    keywords: str = Query(min_length=1),
    city: str | None = None,
    _: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await MapService(settings).search_places(keywords, city)


@router.get("/places/nearby", response_model=PlaceSearchResponse)
async def nearby(
    location: str,
    keywords: str | None = None,
    radius: int = Query(default=3000, ge=100, le=50000),
    _: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await MapService(settings).nearby(location, keywords, radius)


@router.get("/routes", response_model=RouteResponse)
async def route(
    origin: str,
    destination: str,
    mode: str = Query(default="walking", pattern="^(walking|driving|transit|bicycling)$"),
    city: str | None = None,
    _: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await MapService(settings).route(origin, destination, mode, city)


@router.get("/weather", response_model=WeatherResponse)
async def weather(
    city: str,
    _: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await MapService(settings).weather(city)


@router.get("/geocode", response_model=GeocodeResponse)
async def geocode(
    address: str,
    city: str | None = None,
    _: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> dict:
    return await MapService(settings).geocode(address, city)


@router.get("/static")
async def static_map(
    location: str,
    label: str = "目的地",
    _: CurrentUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    if not settings.amap_configured:
        raise ExternalServiceError("高德地图", "未配置高德 Key，无法生成地图预览")
    params = {
        "location": location,
        "zoom": 13,
        "size": "640*360",
        "scale": 2,
        "markers": f"mid,,A:{location}",
        "labels": f"{label},2,0,16,0xFFFFFF,0x2A6FBB:{location}",
        "key": settings.amap_api_key,
    }
    url = f"{settings.amap_base_url.rstrip('/')}/v3/staticmap?{urlencode(params)}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url)
    except httpx.HTTPError as exc:
        raise ExternalServiceError("高德地图", str(exc)) from exc
    if response.status_code >= 400:
        raise ExternalServiceError("高德地图", response.text, {"status_code": response.status_code})
    return StreamingResponse(iter([response.content]), media_type=response.headers.get("content-type", "image/png"))
