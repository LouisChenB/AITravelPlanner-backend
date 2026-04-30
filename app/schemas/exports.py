from __future__ import annotations

from app.schemas.common import APIModel, ExportType, TimestampedModel


class ExportRequest(APIModel):
    export_type: ExportType
    title: str | None = None
    include_budget: bool = True
    include_notes: bool = True
    style: str | None = None
    async_export: bool = False


class ExportJob(TimestampedModel):
    trip_id: str
    user_id: str
    export_type: ExportType
    status: str
    title: str | None = None
    file_url: str | None = None
    content: str | None = None
    error: str | None = None
