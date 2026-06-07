from __future__ import annotations

from urllib.parse import urljoin

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError


class StorageService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def upload_bytes(self, path: str, content: bytes, content_type: str) -> str:
        if not self.settings.supabase_configured:
            raise ExternalServiceError("Supabase Storage", "未配置 Supabase，无法上传导出文件")
        return await self._upload_supabase(path, content, content_type)

    async def _upload_supabase(self, path: str, content: bytes, content_type: str) -> str:
        assert self.settings.supabase_url
        assert self.settings.supabase_anon_key
        assert self.settings.supabase_service_role_key
        url = urljoin(
            self.settings.supabase_url.rstrip("/") + "/",
            f"storage/v1/object/{self.settings.supabase_storage_bucket}/{path}",
        )
        headers = {
            "apikey": self.settings.supabase_anon_key,
            "Authorization": f"Bearer {self.settings.supabase_service_role_key}",
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, headers=headers, content=content)
        if response.status_code >= 400:
            raise ExternalServiceError("Supabase Storage", response.text, {"status_code": response.status_code})
        return urljoin(
            self.settings.supabase_url.rstrip("/") + "/",
            f"storage/v1/object/public/{self.settings.supabase_storage_bucket}/{path}",
        )
