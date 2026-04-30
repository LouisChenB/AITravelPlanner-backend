from __future__ import annotations

from typing import Any


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(message)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "请先登录后再访问该功能") -> None:
        super().__init__(401, "unauthorized", message)


class ForbiddenError(AppError):
    def __init__(self, message: str = "没有权限执行该操作") -> None:
        super().__init__(403, "forbidden", message)


class NotFoundError(AppError):
    def __init__(self, resource: str = "资源") -> None:
        super().__init__(404, "not_found", f"{resource}不存在")


class ExternalServiceError(AppError):
    def __init__(self, service: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(502, "external_service_error", f"{service}: {message}", details)
