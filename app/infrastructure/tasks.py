from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import uuid4


class InProcessTaskQueue:
    """Small local task queue used in development.

    The service layer depends on this narrow interface so production can replace it
    with Celery/RQ without changing route code.
    """

    def __init__(self) -> None:
        self.tasks: dict[str, dict[str, Any]] = {}

    def enqueue(self, coro_factory: Callable[[], Awaitable[Any]]) -> str:
        task_id = str(uuid4())
        self.tasks[task_id] = {"id": task_id, "status": "queued", "result": None, "error": None}
        asyncio.create_task(self._run(task_id, coro_factory))
        return task_id

    async def _run(self, task_id: str, coro_factory: Callable[[], Awaitable[Any]]) -> None:
        self.tasks[task_id]["status"] = "running"
        try:
            self.tasks[task_id]["result"] = await coro_factory()
            self.tasks[task_id]["status"] = "succeeded"
        except Exception as exc:  # pragma: no cover - defensive task boundary
            self.tasks[task_id]["status"] = "failed"
            self.tasks[task_id]["error"] = str(exc)

    def get(self, task_id: str) -> dict[str, Any] | None:
        return self.tasks.get(task_id)


task_queue = InProcessTaskQueue()
