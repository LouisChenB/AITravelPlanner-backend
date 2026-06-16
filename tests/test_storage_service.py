from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from app.core.exceptions import ExternalServiceError
from app.infrastructure.storage import StorageService


class MissingBucketAsyncClient:
    def __init__(self, *, timeout: float) -> None:
        del timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> bool:
        del exc_type, exc, traceback
        return False

    async def post(self, url: str, *, headers: dict[str, str], content: bytes) -> httpx.Response:
        del headers, content
        request = httpx.Request("POST", url)
        return httpx.Response(
            400,
            text='{"statusCode":"404","error":"Bucket not found","message":"Bucket not found"}',
            request=request,
        )


class StorageServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_upload_reports_missing_storage_bucket_clearly(self) -> None:
        settings = SimpleNamespace(
            supabase_configured=True,
            supabase_url="https://example.supabase.co",
            supabase_anon_key="anon-key",
            supabase_service_role_key="service-role-key",
            supabase_storage_bucket="travel-exports",
        )

        with (
            patch("app.infrastructure.storage.httpx.AsyncClient", MissingBucketAsyncClient),
            self.assertRaises(ExternalServiceError) as raised,
            self.assertLogs("app.infrastructure.storage", level="WARNING") as logs,
        ):
            await StorageService(settings).upload_bytes(
                "exports/trip/export.pdf",
                b"%PDF",
                "application/pdf",
            )

        self.assertIn("Storage bucket travel-exports 不存在", str(raised.exception))
        self.assertEqual(raised.exception.details["status_code"], 400)
        self.assertEqual(raised.exception.details["bucket"], "travel-exports")
        self.assertIn("Storage upload returned error", "\n".join(logs.output))
