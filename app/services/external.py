from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)


class KimiClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def chat_text(self, system_prompt: str, user_prompt: str) -> str | None:
        if not self.settings.kimi_configured:
            return None
        payload = {
            "model": self.settings.kimi_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.3,
        }
        headers = {
            "Authorization": f"Bearer {self.settings.kimi_api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.settings.kimi_base_url.rstrip('/')}/chat/completions"
        async with httpx.AsyncClient(timeout=self.settings.kimi_timeout_seconds) as client:
            response = await client.post(url, json=payload, headers=headers)
        if response.status_code >= 400:
            raise ExternalServiceError("Kimi", response.text, {"status_code": response.status_code})
        data = response.json()
        return data["choices"][0]["message"]["content"]

    async def chat_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any] | None:
        text = await self.chat_text(
            system_prompt + "\n请只返回 JSON，不要返回 Markdown 说明。",
            user_prompt,
        )
        if text is None:
            return None
        try:
            return json.loads(_extract_json(text))
        except json.JSONDecodeError as exc:
            logger.warning("Kimi JSON parse failed: %s; content=%s", exc, text[:500])
            return None


class AMapClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search_places(self, keywords: str, city: str | None = None) -> dict:
        if not self.settings.amap_configured:
            return {
                "provider": "amap",
                "fallback": True,
                "places": [{"name": keywords, "city": city, "source": "fallback"}],
            }
        data = await self._get(
            "/v3/place/text",
            {"keywords": keywords, "city": city, "offset": 20, "extensions": "all"},
        )
        return {"provider": "amap", "fallback": False, "places": data.get("pois", [])}

    async def nearby(self, location: str, keywords: str | None = None, radius: int = 3000) -> dict:
        if not self.settings.amap_configured:
            return {"provider": "amap", "fallback": True, "places": []}
        data = await self._get(
            "/v3/place/around",
            {"location": location, "keywords": keywords, "radius": radius, "extensions": "all"},
        )
        return {"provider": "amap", "fallback": False, "places": data.get("pois", [])}

    async def route(self, origin: str, destination: str, mode: str, city: str | None = None) -> dict:
        if not self.settings.amap_configured:
            return {
                "provider": "amap",
                "fallback": True,
                "routes": [
                    {
                        "mode": mode,
                        "origin": origin,
                        "destination": destination,
                        "duration": None,
                        "distance": None,
                    }
                ],
            }
        path = {
            "walking": "/v3/direction/walking",
            "driving": "/v3/direction/driving",
            "transit": "/v3/direction/transit/integrated",
            "bicycling": "/v4/direction/bicycling",
        }[mode]
        params = {"origin": origin, "destination": destination, "city": city}
        data = await self._get(path, params)
        return {"provider": "amap", "fallback": False, "routes": [data.get("route", data)]}

    async def geocode(self, address: str, city: str | None = None) -> dict:
        if not self.settings.amap_configured:
            return {"provider": "amap", "fallback": True, "address": address, "location": None, "raw": None}
        data = await self._get("/v3/geocode/geo", {"address": address, "city": city})
        geocodes = data.get("geocodes") or []
        location = None
        if geocodes and geocodes[0].get("location"):
            lng, lat = geocodes[0]["location"].split(",", 1)
            location = {"longitude": float(lng), "latitude": float(lat)}
        return {"provider": "amap", "fallback": False, "address": address, "location": location, "raw": data}

    async def weather(self, city: str) -> dict:
        if not self.settings.amap_configured:
            return {
                "provider": "amap",
                "fallback": True,
                "city": city,
                "weather": {"notice": "未配置高德 Key，返回本地降级天气"},
            }
        data = await self._get("/v3/weather/weatherInfo", {"city": city, "extensions": "all"})
        return {"provider": "amap", "fallback": False, "city": city, "weather": data}

    async def _get(self, path: str, params: dict[str, Any]) -> dict:
        params = {key: value for key, value in params.items() if value is not None}
        params["key"] = self.settings.amap_api_key
        url = f"{self.settings.amap_base_url.rstrip('/')}{path}"
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params)
        if response.status_code >= 400:
            raise ExternalServiceError("高德地图", response.text, {"status_code": response.status_code})
        data = response.json()
        if str(data.get("status", "1")) == "0":
            raise ExternalServiceError("高德地图", data.get("info", "请求失败"), data)
        return data


class SpeechClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def transcribe_base64(self, audio_base64: str) -> str:
        if not all(
            [self.settings.iflytek_app_id, self.settings.iflytek_api_key, self.settings.iflytek_api_secret]
        ):
            raise ExternalServiceError("科大讯飞语音识别", "未配置讯飞凭证，无法识别音频")
        # 讯飞 IAT 使用 WebSocket 鉴权和分片传输。这里先校验输入并保留统一适配器入口，
        # 生产环境可在该方法内接入完整 WebSocket 实现。
        try:
            base64.b64decode(audio_base64, validate=True)
        except ValueError as exc:
            raise ExternalServiceError("科大讯飞语音识别", "音频不是合法 Base64") from exc
        raise ExternalServiceError("科大讯飞语音识别", "讯飞 WebSocket 适配器尚未启用，请前端传 transcript")


def _extract_json(text: str) -> str:
    match = re.search(r"```(?:json)?\s*(\{.*?})\s*```", text, flags=re.S)
    if match:
        return match.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]
    return text
