from __future__ import annotations

import logging
from time import perf_counter
from typing import Any, Protocol
from urllib.parse import urljoin

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)


class Database(Protocol):
    async def select(
        self,
        table: str,
        filters: dict[str, Any] | None = None,
        *,
        select: str = "*",
        order_by: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]: ...

    async def get(self, table: str, filters: dict[str, Any]) -> dict[str, Any] | None: ...

    async def insert(self, table: str, payload: dict[str, Any]) -> dict[str, Any]: ...

    async def update(
        self, table: str, filters: dict[str, Any], payload: dict[str, Any]
    ) -> list[dict[str, Any]]: ...

    async def delete(self, table: str, filters: dict[str, Any]) -> list[dict[str, Any]]: ...

    async def upsert(self, table: str, payload: dict[str, Any], conflict_key: str) -> dict[str, Any]: ...


class SupabaseDatabase:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        assert settings.supabase_url
        assert settings.supabase_anon_key
        assert settings.supabase_service_role_key
        self.rest_url = urljoin(settings.supabase_url.rstrip("/") + "/", "rest/v1/")

    async def select(
        self,
        table: str,
        filters: dict[str, Any] | None = None,
        *,
        select: str = "*",
        order_by: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, str | int] = {"select": select}
        if order_by:
            params["order"] = order_by
        if limit is not None:
            params["limit"] = limit
        for key, value in (filters or {}).items():
            if isinstance(value, (list, tuple, set)):
                encoded = ",".join(f'"{item}"' for item in value)
                params[key] = f"in.({encoded})"
            else:
                params[key] = f"eq.{value}"
        return await self._request("GET", table, params=params)

    async def get(self, table: str, filters: dict[str, Any]) -> dict[str, Any] | None:
        rows = await self.select(table, filters, limit=1)
        return rows[0] if rows else None

    async def insert(self, table: str, payload: dict[str, Any]) -> dict[str, Any]:
        rows = await self._request("POST", table, json=payload, headers={"Prefer": "return=representation"})
        return rows[0]

    async def update(
        self, table: str, filters: dict[str, Any], payload: dict[str, Any]
    ) -> list[dict[str, Any]]:
        params = {key: f"eq.{value}" for key, value in filters.items()}
        return await self._request(
            "PATCH",
            table,
            params=params,
            json=payload,
            headers={"Prefer": "return=representation"},
        )

    async def delete(self, table: str, filters: dict[str, Any]) -> list[dict[str, Any]]:
        params = {key: f"eq.{value}" for key, value in filters.items()}
        return await self._request("DELETE", table, params=params, headers={"Prefer": "return=representation"})

    async def upsert(self, table: str, payload: dict[str, Any], conflict_key: str) -> dict[str, Any]:
        rows = await self._request(
            "POST",
            table,
            params={"on_conflict": conflict_key},
            json=payload,
            headers={"Prefer": "resolution=merge-duplicates,return=representation"},
        )
        return rows[0]

    async def _request(
        self,
        method: str,
        table: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        url = urljoin(self.rest_url, table)
        merged_headers = {
            "apikey": self.settings.supabase_anon_key,
            "Authorization": f"Bearer {self.settings.supabase_service_role_key}",
            "Content-Type": "application/json",
        }
        merged_headers.update(headers or {})
        started_at = perf_counter()
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.request(method, url, params=params, json=json, headers=merged_headers)
        except httpx.HTTPError as exc:
            logger.warning(
                "Database request failed",
                extra={
                    "event": "database.request_failed",
                    "provider": "supabase",
                    "method": method,
                    "table": table,
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            raise ExternalServiceError("Supabase", str(exc)) from exc
        duration_ms = round((perf_counter() - started_at) * 1000, 2)
        if response.status_code >= 400:
            logger.warning(
                "Database request returned error",
                extra={
                    "event": "database.request_error",
                    "provider": "supabase",
                    "method": method,
                    "table": table,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
            raise ExternalServiceError("Supabase", response.text, {"status_code": response.status_code})
        if not response.content:
            logger.debug(
                "Database request completed",
                extra={
                    "event": "database.request",
                    "provider": "supabase",
                    "method": method,
                    "table": table,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                    "row_count": 0,
                },
            )
            return []
        data = response.json()
        rows = data if isinstance(data, list) else [data]
        logger.debug(
            "Database request completed",
            extra={
                "event": "database.request",
                "provider": "supabase",
                "method": method,
                "table": table,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "row_count": len(rows),
            },
        )
        return rows

def get_database(settings: Settings) -> Database:
    if not settings.supabase_configured:
        raise ExternalServiceError("Supabase", "未配置 Supabase URL、Anon Key 或 Service Role Key，无法初始化数据库连接")
    return SupabaseDatabase(settings)
