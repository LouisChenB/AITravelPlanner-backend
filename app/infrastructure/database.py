from __future__ import annotations

import copy
import time
from functools import lru_cache
from typing import Any, Protocol
from urllib.parse import urljoin
from uuid import uuid4

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError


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


class MemoryDatabase:
    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {}

    async def select(
        self,
        table: str,
        filters: dict[str, Any] | None = None,
        *,
        select: str = "*",
        order_by: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        del select
        rows = [copy.deepcopy(row) for row in self.tables.get(table, [])]
        filters = filters or {}
        for key, value in filters.items():
            if isinstance(value, (list, tuple, set)):
                rows = [row for row in rows if row.get(key) in value]
            else:
                rows = [row for row in rows if row.get(key) == value]
        if order_by:
            field, _, direction = order_by.partition(".")
            rows.sort(key=lambda row: _sort_value(row.get(field)), reverse=direction == "desc")
        if limit is not None:
            rows = rows[:limit]
        return rows

    async def get(self, table: str, filters: dict[str, Any]) -> dict[str, Any] | None:
        rows = await self.select(table, filters, limit=1)
        return rows[0] if rows else None

    async def insert(self, table: str, payload: dict[str, Any]) -> dict[str, Any]:
        row = copy.deepcopy(payload)
        row.setdefault("id", str(uuid4()))
        now = _now_iso()
        row.setdefault("created_at", now)
        row.setdefault("updated_at", now)
        self.tables.setdefault(table, []).append(row)
        return copy.deepcopy(row)

    async def update(
        self, table: str, filters: dict[str, Any], payload: dict[str, Any]
    ) -> list[dict[str, Any]]:
        updated: list[dict[str, Any]] = []
        for row in self.tables.setdefault(table, []):
            if _matches(row, filters):
                row.update(copy.deepcopy(payload))
                row["updated_at"] = _now_iso()
                updated.append(copy.deepcopy(row))
        return updated

    async def delete(self, table: str, filters: dict[str, Any]) -> list[dict[str, Any]]:
        existing = self.tables.setdefault(table, [])
        deleted = [copy.deepcopy(row) for row in existing if _matches(row, filters)]
        self.tables[table] = [row for row in existing if not _matches(row, filters)]
        return deleted

    async def upsert(self, table: str, payload: dict[str, Any], conflict_key: str) -> dict[str, Any]:
        value = payload.get(conflict_key)
        if value is None:
            return await self.insert(table, payload)
        rows = await self.update(table, {conflict_key: value}, payload)
        if rows:
            return rows[0]
        return await self.insert(table, payload)


class SupabaseDatabase:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        assert settings.supabase_url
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
            "apikey": self.settings.supabase_anon_key or "",
            "Authorization": f"Bearer {self.settings.supabase_service_key or self.settings.supabase_anon_key}",
            "Content-Type": "application/json",
        }
        merged_headers.update(headers or {})
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.request(method, url, params=params, json=json, headers=merged_headers)
        if response.status_code >= 400:
            raise ExternalServiceError("Supabase", response.text, {"status_code": response.status_code})
        if not response.content:
            return []
        data = response.json()
        return data if isinstance(data, list) else [data]


def _matches(row: dict[str, Any], filters: dict[str, Any]) -> bool:
    return all(row.get(key) == value for key, value in filters.items())


def _sort_value(value: Any) -> tuple[int, Any]:
    if value is None:
        return (2, "")
    if isinstance(value, (int, float)):
        return (0, value)
    return (1, str(value))


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


@lru_cache
def _memory_database() -> MemoryDatabase:
    return MemoryDatabase()


def get_database(settings: Settings) -> Database:
    if settings.supabase_configured:
        return SupabaseDatabase(settings)
    return _memory_database()
