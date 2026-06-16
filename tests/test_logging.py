from __future__ import annotations

import json
import logging
import tempfile
import unittest
from pathlib import Path

from app.core.logging import JsonFormatter, configure_logging


class LoggingConfigurationTests(unittest.TestCase):
    def test_json_formatter_uses_east_eight_timezone_by_default(self) -> None:
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="hello",
            args=(),
            exc_info=None,
        )
        record.created = 0

        payload = json.loads(JsonFormatter().format(record))

        self.assertEqual(payload["timestamp"], "1970-01-01T08:00:00+08:00")

    def test_configure_logging_writes_to_local_file(self) -> None:
        root = logging.getLogger()
        previous_handlers = list(root.handlers)
        previous_level = root.level
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "app.log"
            try:
                configure_logging("INFO", "json", str(log_file))
                logging.getLogger("local.file.test").info("local file marker 中文")
            finally:
                for handler in logging.getLogger().handlers:
                    handler.flush()
                    handler.close()
                root.handlers.clear()
                for handler in previous_handlers:
                    root.addHandler(handler)
                root.setLevel(previous_level)

            raw_content = log_file.read_bytes()
            content = raw_content.decode("utf-8-sig")

        self.assertTrue(raw_content.startswith(b"\xef\xbb\xbf"))
        self.assertIn("local file marker 中文", content)
        self.assertIn("+08:00", content)

    def test_configure_logging_defaults_to_text_format(self) -> None:
        root = logging.getLogger()
        previous_handlers = list(root.handlers)
        previous_level = root.level
        with tempfile.TemporaryDirectory() as temp_dir:
            log_file = Path(temp_dir) / "app.log"
            try:
                configure_logging("INFO", log_file_path=str(log_file))
                logging.getLogger("local.text.test").info("plain text marker 中文")
            finally:
                for handler in logging.getLogger().handlers:
                    handler.flush()
                    handler.close()
                root.handlers.clear()
                for handler in previous_handlers:
                    root.addHandler(handler)
                root.setLevel(previous_level)

            content = log_file.read_text(encoding="utf-8-sig")

        self.assertIn("INFO [local.text.test]", content)
        self.assertIn("plain text marker 中文", content)
        self.assertFalse(content.lstrip().startswith("{"))

    def test_configure_logging_suppresses_watchfiles_info_noise(self) -> None:
        root = logging.getLogger()
        previous_handlers = list(root.handlers)
        previous_level = root.level
        watchfiles_logger = logging.getLogger("watchfiles.main")
        previous_watchfiles_level = watchfiles_logger.level
        try:
            configure_logging("INFO", "json", None)

            self.assertGreaterEqual(watchfiles_logger.getEffectiveLevel(), logging.WARNING)
        finally:
            for handler in root.handlers:
                handler.close()
            root.handlers.clear()
            for handler in previous_handlers:
                root.addHandler(handler)
            root.setLevel(previous_level)
            watchfiles_logger.setLevel(previous_watchfiles_level)

    def test_configure_logging_suppresses_uvicorn_access_duplication(self) -> None:
        root = logging.getLogger()
        previous_handlers = list(root.handlers)
        previous_level = root.level
        uvicorn_access_logger = logging.getLogger("uvicorn.access")
        previous_uvicorn_level = uvicorn_access_logger.level
        previous_uvicorn_propagate = uvicorn_access_logger.propagate
        try:
            configure_logging("INFO", "json", None)

            self.assertGreaterEqual(uvicorn_access_logger.getEffectiveLevel(), logging.WARNING)
            self.assertFalse(uvicorn_access_logger.propagate)
        finally:
            for handler in root.handlers:
                handler.close()
            root.handlers.clear()
            for handler in previous_handlers:
                root.addHandler(handler)
            root.setLevel(previous_level)
            uvicorn_access_logger.setLevel(previous_uvicorn_level)
            uvicorn_access_logger.propagate = previous_uvicorn_propagate

    def test_json_formatter_keeps_chinese_visible(self) -> None:
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="中文内容",
            args=(),
            exc_info=None,
        )

        content = JsonFormatter().format(record)

        self.assertIn("中文内容", content)
        self.assertNotIn("\\u4e2d", content)
