from __future__ import annotations

from pydantic import Field

from app.schemas.common import APIModel, GeoPoint


class PlaceSearchResponse(APIModel):
    provider: str
    fallback: bool = False
    places: list[dict]


class RouteQuery(APIModel):
    origin: str = Field(description="经纬度字符串或地址")
    destination: str = Field(description="经纬度字符串或地址")
    mode: str = Field(default="walking", pattern="^(walking|driving|transit|bicycling)$")
    city: str | None = None


class RouteResponse(APIModel):
    provider: str
    fallback: bool = False
    routes: list[dict]


class WeatherResponse(APIModel):
    provider: str
    fallback: bool = False
    city: str
    weather: dict


class GeocodeResponse(APIModel):
    provider: str
    fallback: bool = False
    address: str | None = None
    location: GeoPoint | None = None
    raw: dict | None = None
