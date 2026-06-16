from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import json
import logging
import re
from email.utils import formatdate
from time import perf_counter
from typing import Any
from urllib.parse import urlencode, urlparse

import httpx
import websockets
from httpx import TimeoutException

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)


class KimiClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def chat_text(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        max_tokens: int | None = None,
    ) -> str | None:
        provider = self.settings.llm_provider.lower()
        provider_name = "Qwen" if provider == "qwen" else "Kimi"
        if not self.settings.llm_configured:
            logger.warning(
                "External service unconfigured",
                extra={"event": "external.unconfigured", "provider": provider, "operation": "chat_text"},
            )
            return None
        payload = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.3,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
        started_at = perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
                response = await client.post(url, json=payload, headers=headers)
        except TimeoutException as exc:
            logger.warning(
                "External request timed out",
                extra={
                    "event": "external.request_timeout",
                    "provider": provider,
                    "operation": "chat_text",
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            raise ExternalServiceError(
                provider_name,
                "模型响应超时，请缩短出行天数或稍后重试",
                {"timeout_seconds": self.settings.llm_timeout_seconds},
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "External request failed",
                extra={
                    "event": "external.request_failed",
                    "provider": provider,
                    "operation": "chat_text",
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            raise ExternalServiceError(provider_name, str(exc)) from exc
        duration_ms = round((perf_counter() - started_at) * 1000, 2)
        if response.status_code >= 400:
            logger.warning(
                "External request returned error",
                extra={
                    "event": "external.request_error",
                    "provider": provider,
                    "operation": "chat_text",
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
            raise ExternalServiceError(provider_name, response.text, {"status_code": response.status_code})
        logger.info(
            "External request completed",
            extra={
                "event": "external.request",
                "provider": provider,
                "operation": "chat_text",
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "model": self.settings.llm_model,
            },
        )
        data = response.json()
        return data["choices"][0]["message"]["content"]

    async def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        max_tokens: int | None = None,
    ) -> dict[str, Any] | None:
        text = await self.chat_text(
            system_prompt + "\n请只返回 JSON，不要返回 Markdown 说明。",
            user_prompt,
            max_tokens=max_tokens,
        )
        if text is None:
            return None
        logger.info(
            "LLM raw response content: %s",
            text,
            extra={
                "event": "external.llm_raw_response",
                "provider": self.settings.llm_provider.lower(),
            },
        )
        try:
            return json.loads(_extract_json(text))
        except json.JSONDecodeError as exc:
            logger.warning("LLM JSON parse failed: %s; content=%s", exc, text)
            return None


class AMapClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search_places(self, keywords: str, city: str | None = None) -> dict:
        if not self.settings.amap_configured:
            logger.warning(
                "External service unconfigured",
                extra={"event": "external.unconfigured", "provider": "amap", "operation": "search_places"},
            )
            raise ExternalServiceError("高德地图", "未配置高德 Key，无法搜索地点")
        data = await self._get(
            "/v3/place/text",
            {"keywords": keywords, "city": city, "offset": 20, "extensions": "all"},
        )
        return {"provider": "amap", "places": data.get("pois", [])}

    async def nearby(self, location: str, keywords: str | None = None, radius: int = 3000) -> dict:
        if not self.settings.amap_configured:
            logger.warning(
                "External service unconfigured",
                extra={"event": "external.unconfigured", "provider": "amap", "operation": "nearby"},
            )
            raise ExternalServiceError("高德地图", "未配置高德 Key，无法搜索周边地点")
        data = await self._get(
            "/v3/place/around",
            {"location": location, "keywords": keywords, "radius": radius, "extensions": "all"},
        )
        return {"provider": "amap", "places": data.get("pois", [])}

    async def route(self, origin: str, destination: str, mode: str, city: str | None = None) -> dict:
        if not self.settings.amap_configured:
            logger.warning(
                "External service unconfigured",
                extra={"event": "external.unconfigured", "provider": "amap", "operation": "route"},
            )
            raise ExternalServiceError("高德地图", "未配置高德 Key，无法规划路线")
        path = {
            "walking": "/v3/direction/walking",
            "driving": "/v3/direction/driving",
            "transit": "/v3/direction/transit/integrated",
            "bicycling": "/v4/direction/bicycling",
        }[mode]
        params = {"origin": origin, "destination": destination, "city": city}
        data = await self._get(path, params)
        return {"provider": "amap", "routes": [data.get("route", data)]}

    async def geocode(self, address: str, city: str | None = None) -> dict:
        if not self.settings.amap_configured:
            logger.warning(
                "External service unconfigured",
                extra={"event": "external.unconfigured", "provider": "amap", "operation": "geocode"},
            )
            raise ExternalServiceError("高德地图", "未配置高德 Key，无法解析地址")
        data = await self._get("/v3/geocode/geo", {"address": address, "city": city})
        geocodes = data.get("geocodes") or []
        location = None
        if geocodes and geocodes[0].get("location"):
            lng, lat = geocodes[0]["location"].split(",", 1)
            location = {"longitude": float(lng), "latitude": float(lat)}
        return {"provider": "amap", "address": address, "location": location, "raw": data}

    async def weather(self, city: str) -> dict:
        if not self.settings.amap_configured:
            logger.warning(
                "External service unconfigured",
                extra={"event": "external.unconfigured", "provider": "amap", "operation": "weather"},
            )
            raise ExternalServiceError("高德地图", "未配置高德 Key，无法查询天气")
        data = await self._get("/v3/weather/weatherInfo", {"city": city, "extensions": "all"})
        return {"provider": "amap", "city": city, "weather": data}

    async def _get(self, path: str, params: dict[str, Any]) -> dict:
        params = {key: value for key, value in params.items() if value is not None}
        params["key"] = self.settings.amap_api_key
        url = f"{self.settings.amap_base_url.rstrip('/')}{path}"
        started_at = perf_counter()
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(url, params=params)
        except httpx.HTTPError as exc:
            logger.warning(
                "External request failed",
                extra={
                    "event": "external.request_failed",
                    "provider": "amap",
                    "operation": path,
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            raise ExternalServiceError("高德地图", str(exc)) from exc
        duration_ms = round((perf_counter() - started_at) * 1000, 2)
        if response.status_code >= 400:
            logger.warning(
                "External request returned error",
                extra={
                    "event": "external.request_error",
                    "provider": "amap",
                    "operation": path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
            raise ExternalServiceError("高德地图", response.text, {"status_code": response.status_code})
        data = response.json()
        if str(data.get("status", "1")) == "0":
            logger.warning(
                "External request returned business error",
                extra={
                    "event": "external.business_error",
                    "provider": "amap",
                    "operation": path,
                    "duration_ms": duration_ms,
                    "info": data.get("info", "请求失败"),
                },
            )
            raise ExternalServiceError("高德地图", data.get("info", "请求失败"), data)
        logger.info(
            "External request completed",
            extra={
                "event": "external.request",
                "provider": "amap",
                "operation": path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return data


class SpeechClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def transcribe_base64(
        self,
        audio_base64: str,
        *,
        audio_format: str = "audio/L16;rate=16000",
        encoding: str = "raw",
    ) -> str:
        if not self.settings.iflytek_configured:
            logger.warning(
                "External service unconfigured",
                extra={"event": "external.unconfigured", "provider": "iflytek", "operation": "transcribe"},
            )
            raise ExternalServiceError("科大讯飞语音识别", "未配置讯飞 AppID、API Key 或 API Secret")
        try:
            audio = base64.b64decode(audio_base64, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ExternalServiceError("科大讯飞语音识别", "音频不是合法 Base64") from exc
        if not audio:
            raise ExternalServiceError("科大讯飞语音识别", "音频内容为空")

        transcript_parts: dict[int, str] = {}
        websocket_url = self._authorized_url()
        started_at = perf_counter()
        try:
            async with websockets.connect(
                websocket_url,
                open_timeout=self.settings.iflytek_iat_timeout_seconds,
                close_timeout=5,
            ) as websocket:
                receiver = asyncio.create_task(self._receive_transcript(websocket, transcript_parts))
                await self._send_audio(websocket, audio, audio_format=audio_format, encoding=encoding)
                await asyncio.wait_for(receiver, timeout=self.settings.iflytek_iat_timeout_seconds)
        except ExternalServiceError:
            logger.warning(
                "External request returned error",
                extra={
                    "event": "external.request_error",
                    "provider": "iflytek",
                    "operation": "transcribe",
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
            )
            raise
        except TimeoutError as exc:
            logger.warning(
                "External request timed out",
                extra={
                    "event": "external.timeout",
                    "provider": "iflytek",
                    "operation": "transcribe",
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
            )
            raise ExternalServiceError("科大讯飞语音识别", "识别超时") from exc
        except Exception as exc:
            logger.warning(
                "External request failed",
                extra={
                    "event": "external.request_failed",
                    "provider": "iflytek",
                    "operation": "transcribe",
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            raise ExternalServiceError("科大讯飞语音识别", str(exc)) from exc

        transcript = "".join(transcript_parts[index] for index in sorted(transcript_parts)).strip()
        if not transcript:
            raise ExternalServiceError("科大讯飞语音识别", "未返回识别文本")
        logger.info(
            "External request completed",
            extra={
                "event": "external.request",
                "provider": "iflytek",
                "operation": "transcribe",
                "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                "audio_bytes": len(audio),
            },
        )
        return transcript

    async def _send_audio(
        self,
        websocket: Any,
        audio: bytes,
        *,
        audio_format: str,
        encoding: str,
    ) -> None:
        chunk_size = 1280
        chunks = [audio[index : index + chunk_size] for index in range(0, len(audio), chunk_size)]
        for index, chunk in enumerate(chunks):
            status = 0 if index == 0 else 1
            frame: dict[str, Any] = {
                "data": {
                    "status": status,
                    "format": audio_format,
                    "encoding": encoding,
                    "audio": base64.b64encode(chunk).decode("utf-8"),
                }
            }
            if status == 0:
                frame["common"] = {"app_id": self.settings.iflytek_app_id}
                frame["business"] = {
                    "language": "zh_cn",
                    "domain": "iat",
                    "accent": "mandarin",
                    "vad_eos": 10000,
            }
            await websocket.send(json.dumps(frame, ensure_ascii=False))
            await asyncio.sleep(0.04)
        await websocket.send(
            json.dumps(
                {
                    "data": {
                        "status": 2,
                        "format": audio_format,
                        "encoding": encoding,
                        "audio": "",
                    }
                },
                ensure_ascii=False,
            )
        )

    async def _receive_transcript(self, websocket: Any, transcript_parts: dict[int, str]) -> None:
        async for message in websocket:
            payload = json.loads(message)
            code = payload.get("code", 0)
            if code != 0:
                raise ExternalServiceError(
                    "科大讯飞语音识别",
                    payload.get("message", "识别失败"),
                    {"code": code, "sid": payload.get("sid")},
                )
            data = payload.get("data") or {}
            result = data.get("result") or {}
            sn_value = result.get("sn")
            sn = int(sn_value) if sn_value is not None else len(transcript_parts)
            words = []
            for word_group in result.get("ws", []):
                for candidate in word_group.get("cw", []):
                    word = candidate.get("w")
                    if word:
                        words.append(word)
            if words:
                transcript_parts[sn] = "".join(words)
            if data.get("status") == 2:
                return

    def _authorized_url(self) -> str:
        parsed = urlparse(self.settings.iflytek_iat_url)
        host = parsed.netloc
        path = parsed.path or "/v2/iat"
        date = formatdate(usegmt=True)
        signature_origin = f"host: {host}\ndate: {date}\nGET {path} HTTP/1.1"
        signature = base64.b64encode(
            hmac.new(
                str(self.settings.iflytek_api_secret).encode("utf-8"),
                signature_origin.encode("utf-8"),
                hashlib.sha256,
            ).digest()
        ).decode("utf-8")
        authorization_origin = (
            f'api_key="{self.settings.iflytek_api_key}", '
            'algorithm="hmac-sha256", '
            'headers="host date request-line", '
            f'signature="{signature}"'
        )
        authorization = base64.b64encode(authorization_origin.encode("utf-8")).decode("utf-8")
        return f"{self.settings.iflytek_iat_url}?{urlencode({'authorization': authorization, 'date': date, 'host': host})}"


def _extract_json(text: str) -> str:
    match = re.search(r"```(?:json)?\s*(\{.*?})\s*```", text, flags=re.S)
    if match:
        return match.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]
    return text
