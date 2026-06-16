from __future__ import annotations

import contextvars
import json
import logging
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_request_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)
_user_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("user_id", default=None)

_STANDARD_LOG_RECORD_ATTRS = {
    "args",
    "asctime",
    "created",
    "exc_info",
    "exc_text",
    "filename",
    "funcName",
    "levelname",
    "levelno",
    "lineno",
    "message",
    "module",
    "msecs",
    "msg",
    "name",
    "pathname",
    "process",
    "processName",
    "relativeCreated",
    "stack_info",
    "thread",
    "threadName",
}

_SENSITIVE_KEYWORDS = (
    "authorization",
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "service_role",
    "access_token",
    "refresh_token",
)
_MAX_STRING_LENGTH = 1000
_MAX_SEQUENCE_ITEMS = 20
_DEFAULT_LOG_TIMEZONE = timezone(timedelta(hours=8))
_NOISY_THIRD_PARTY_LOGGERS = ("watchfiles", "watchfiles.main")


def configure_logging(
    level: str,
    log_format: str = "text",
    log_file_path: str | None = "logs/app.log",
) -> None:
    formatter: logging.Formatter
    if log_format.lower() == "text":
        formatter = ContextFormatter(
            "%(asctime)s %(levelname)s [%(name)s] %(request_id)s %(user_id)s %(message)s"
        )
    else:
        formatter = JsonFormatter()

    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file_path:
        path = Path(log_file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(path, encoding="utf-8-sig"))

    for handler in handlers:
        handler.setFormatter(formatter)

    root = logging.getLogger()
    for existing_handler in root.handlers:
        existing_handler.close()
    root.handlers.clear()
    for handler in handlers:
        root.addHandler(handler)
    root.setLevel(_log_level(level))

    for logger_name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(logger_name)
        logger.handlers.clear()
        logger.propagate = True

    uvicorn_access_logger = logging.getLogger("uvicorn.access")
    uvicorn_access_logger.handlers.clear()
    uvicorn_access_logger.setLevel(logging.WARNING)
    uvicorn_access_logger.propagate = False

    for logger_name in _NOISY_THIRD_PARTY_LOGGERS:
        logging.getLogger(logger_name).setLevel(logging.WARNING)


def bind_request_context(
    request_id: str,
) -> tuple[contextvars.Token[str | None], contextvars.Token[str | None]]:
    return _request_id.set(request_id), _user_id.set(None)


def reset_request_context(
    tokens: tuple[contextvars.Token[str | None], contextvars.Token[str | None]],
) -> None:
    request_token, user_token = tokens
    _request_id.reset(request_token)
    _user_id.reset(user_token)


def bind_user_context(user_id: str | None) -> contextvars.Token[str | None]:
    return _user_id.set(user_id)


def get_request_id() -> str | None:
    return _request_id.get()


def sanitize_log_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            text_key = str(key)
            if _is_sensitive_key(text_key):
                sanitized[text_key] = "[REDACTED]"
            else:
                sanitized[text_key] = sanitize_log_value(item)
        return sanitized
    if isinstance(value, str):
        return value if len(value) <= _MAX_STRING_LENGTH else f"{value[:_MAX_STRING_LENGTH]}..."
    if isinstance(value, bytes):
        return f"<bytes:{len(value)}>"
    if isinstance(value, Sequence) and not isinstance(value, str):
        items = [sanitize_log_value(item) for item in value[:_MAX_SEQUENCE_ITEMS]]
        if len(value) > _MAX_SEQUENCE_ITEMS:
            items.append(f"... {len(value) - _MAX_SEQUENCE_ITEMS} more")
        return items
    if isinstance(value, int | float | bool) or value is None:
        return value
    return str(value)


class ContextFormatter(logging.Formatter):
    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:
        created = datetime.fromtimestamp(record.created, _DEFAULT_LOG_TIMEZONE)
        if datefmt:
            return created.strftime(datefmt)
        return created.isoformat(timespec="milliseconds")

    def format(self, record: logging.LogRecord) -> str:
        record.request_id = getattr(record, "request_id", None) or _request_id.get() or "-"
        record.user_id = getattr(record, "user_id", None) or _user_id.get() or "-"
        return super().format(record)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        request_id = getattr(record, "request_id", None) or _request_id.get()
        user_id = getattr(record, "user_id", None) or _user_id.get()
        data: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, _DEFAULT_LOG_TIMEZONE).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        if request_id:
            data["request_id"] = request_id
        if user_id:
            data["user_id"] = user_id

        for key, value in record.__dict__.items():
            if key in _STANDARD_LOG_RECORD_ATTRS or key in data or key.startswith("_"):
                continue
            data[key] = sanitize_log_value(value)

        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            data["stack"] = self.formatStack(record.stack_info)

        return json.dumps(data, ensure_ascii=False, default=str)


def _log_level(level: str) -> int:
    return getattr(logging, level.upper(), logging.INFO)


def _is_sensitive_key(key: str) -> bool:
    normalized = key.lower()
    return any(keyword in normalized for keyword in _SENSITIVE_KEYWORDS)
