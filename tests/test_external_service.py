from __future__ import annotations

import logging
import unittest

from app.services.external import KimiClient


class FakeSettings:
    llm_provider = "qwen"


class LoggingKimiClient(KimiClient):
    def __init__(self, response: str) -> None:
        super().__init__(settings=FakeSettings())
        self.response = response

    async def chat_text(self, *args, **kwargs) -> str:
        return self.response


class KimiClientChatJsonTests(unittest.IsolatedAsyncioTestCase):
    async def test_chat_json_logs_full_raw_model_response(self) -> None:
        marker = "raw-response-marker-after-500-chars"
        response = '{"content":"' + ("x" * 700) + marker + '"}'
        client = LoggingKimiClient(response)

        with self.assertLogs("app.services.external", level=logging.INFO) as logs:
            result = await client.chat_json("system", "user")

        self.assertEqual(result["content"], ("x" * 700) + marker)
        self.assertIn(marker, "\n".join(logs.output))
