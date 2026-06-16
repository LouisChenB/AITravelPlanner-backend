from __future__ import annotations

import logging
from time import perf_counter
from urllib.parse import urljoin

import httpx

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)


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
        started_at = perf_counter()
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, headers=headers, content=content)
        except httpx.HTTPError as exc:
            logger.warning(
                "Storage upload failed",
                extra={
                    "event": "storage.upload_failed",
                    "provider": "supabase_storage",
                    "path": path,
                    "content_type": content_type,
                    "content_bytes": len(content),
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            raise ExternalServiceError("Supabase Storage", str(exc)) from exc
        duration_ms = round((perf_counter() - started_at) * 1000, 2)
        if response.status_code >= 400:
            error_message = response.text
            error_details = {"status_code": response.status_code}
            if "Bucket not found" in response.text:
                error_message = (
                    f"Storage bucket {self.settings.supabase_storage_bucket} 不存在，"
                    "请先在 Supabase Storage 中创建该 bucket，或修正 SUPABASE_STORAGE_BUCKET"
                )
                error_details["bucket"] = self.settings.supabase_storage_bucket
            logger.warning(
                "Storage upload returned error",
                extra={
                    "event": "storage.upload_error",
                    "provider": "supabase_storage",
                    "path": path,
                    "content_type": content_type,
                    "content_bytes": len(content),
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
            raise ExternalServiceError("Supabase Storage", error_message, error_details)
        logger.info(
            "Storage upload completed",
            extra={
                "event": "storage.upload",
                "provider": "supabase_storage",
                "path": path,
                "content_type": content_type,
                "content_bytes": len(content),
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return urljoin(
            self.settings.supabase_url.rstrip("/") + "/",
            f"storage/v1/object/public/{self.settings.supabase_storage_bucket}/{path}",
        )
