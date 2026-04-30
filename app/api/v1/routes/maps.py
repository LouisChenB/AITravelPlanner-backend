from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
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
