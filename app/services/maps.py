from __future__ import annotations

from app.core.config import Settings
from app.services.external import AMapClient


class MapService:
    def __init__(self, settings: Settings) -> None:
        self.client = AMapClient(settings)

    async def search_places(self, keywords: str, city: str | None = None) -> dict:
        return await self.client.search_places(keywords, city)

    async def nearby(self, location: str, keywords: str | None = None, radius: int = 3000) -> dict:
        return await self.client.nearby(location, keywords, radius)

    async def route(self, origin: str, destination: str, mode: str, city: str | None = None) -> dict:
        return await self.client.route(origin, destination, mode, city)

    async def weather(self, city: str) -> dict:
        return await self.client.weather(city)

    async def geocode(self, address: str, city: str | None = None) -> dict:
        return await self.client.geocode(address, city)
