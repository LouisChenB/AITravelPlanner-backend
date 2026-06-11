from __future__ import annotations

import logging
from io import BytesIO
from pathlib import Path
from textwrap import wrap
from time import perf_counter

from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

from app.core.config import Settings
from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.infrastructure.storage import StorageService
from app.schemas.common import ExportType, PermissionLevel
from app.schemas.exports import ExportJob, ExportRequest
from app.services.expenses import ExpenseService
from app.services.itinerary import ItineraryService
from app.services.trips import TripService

audit_logger = logging.getLogger("audit.exports")


class ExportService:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.storage = StorageService(settings)
        self.trips = TripService(db)
        self.itinerary = ItineraryService(db)

    async def create_export(self, user: CurrentUser, trip_id: str, payload: ExportRequest) -> ExportJob:
        await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        row = await self.db.insert(
            "export_jobs",
            {
                "trip_id": trip_id,
                "user_id": user.id,
                "export_type": payload.export_type.value,
                "status": "running",
                "title": payload.title,
            },
        )
        job = ExportJob(**row)
        audit_logger.info(
            "Export job started",
            extra={
                "event": "export.started",
                "trip_id": trip_id,
                "export_id": job.id,
                "export_type": payload.export_type.value,
                "user_id": user.id,
            },
        )
        return await self._finish_export(user, job.id, trip_id, payload)

    async def get_export(self, user: CurrentUser, export_id: str) -> ExportJob:
        row = await self.db.get("export_jobs", {"id": export_id, "user_id": user.id})
        if not row:
            raise ValueError("导出任务不存在")
        return ExportJob(**row)

    async def _finish_export(
        self, user: CurrentUser, job_id: str, trip_id: str, payload: ExportRequest
    ) -> ExportJob:
        started_at = perf_counter()
        try:
            trip = await self.trips.get_trip(user, trip_id, PermissionLevel.view)
            itinerary = await self.itinerary.get_itinerary(user, trip_id)
            expenses = await ExpenseService(self.db, self.settings).list_expenses(user, trip_id)
            markdown = self._markdown(trip, itinerary, expenses, payload)
            file_url = None
            content = markdown
            if payload.export_type == ExportType.pdf:
                file_url = await self.storage.upload_bytes(
                    f"exports/{trip_id}/{job_id}.pdf",
                    self._pdf_bytes(markdown),
                    "application/pdf",
                )
                content = None
            elif payload.export_type == ExportType.image_card:
                file_url = await self.storage.upload_bytes(
                    f"exports/{trip_id}/{job_id}.png",
                    self._image_bytes(markdown),
                    "image/png",
                )
                content = None
            elif payload.export_type == ExportType.calendar:
                content = self._calendar(trip, itinerary)
            elif payload.export_type == ExportType.xiaohongshu:
                content = self._xiaohongshu(markdown)
            rows = await self.db.update(
                "export_jobs",
                {"id": job_id},
                {"status": "completed", "file_url": file_url, "content": content, "error": None},
            )
            audit_logger.info(
                "Export job completed",
                extra={
                    "event": "export.completed",
                    "trip_id": trip_id,
                    "export_id": job_id,
                    "export_type": payload.export_type.value,
                    "user_id": user.id,
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                    "has_file": bool(file_url),
                },
            )
            return ExportJob(**rows[0])
        except Exception as exc:
            audit_logger.warning(
                "Export job failed",
                extra={
                    "event": "export.failed",
                    "trip_id": trip_id,
                    "export_id": job_id,
                    "export_type": payload.export_type.value,
                    "user_id": user.id,
                    "duration_ms": round((perf_counter() - started_at) * 1000, 2),
                },
                exc_info=(type(exc), exc, exc.__traceback__),
            )
            rows = await self.db.update("export_jobs", {"id": job_id}, {"status": "failed", "error": str(exc)})
            return ExportJob(**rows[0])

    def _markdown(self, trip, itinerary, expenses, payload: ExportRequest) -> str:
        lines = [
            f"# {payload.title or trip.title}",
            "",
            f"- 目的地：{trip.destination}",
            f"- 日期：{trip.start_date} 至 {trip.end_date}",
            f"- 人数：{trip.traveler_count}",
            f"- 预算：{trip.budget_total or '未设置'}",
            "",
        ]
        for day in itinerary.days:
            lines.append(f"## Day {day.day_index} {day.date}")
            if day.summary:
                lines.append(day.summary)
            for item in day.items:
                time_range = ""
                if item.start_time:
                    time_range = f"{item.start_time}"
                    if item.end_time:
                        time_range += f"-{item.end_time}"
                lines.append(f"- {time_range} {item.title} [{item.type.value}]")
                if payload.include_notes and item.notes:
                    lines.append(f"  - {item.notes}")
            lines.append("")
        if payload.include_budget:
            lines.append("## 费用")
            actual = sum(expense.amount for expense in expenses)
            lines.append(f"- 已记录支出：{actual:.2f} CNY")
            for expense in expenses:
                lines.append(f"- {expense.occurred_at or ''} {expense.category.value} {expense.amount:.2f} {expense.note or ''}")
        return "\n".join(lines)

    def _xiaohongshu(self, markdown: str) -> str:
        body = markdown.replace("# ", "").replace("## ", "\n")
        return (
            "标题建议：这份旅行路线省心又好改\n\n"
            f"{body}\n\n"
            "避坑提醒：出发前确认营业时间、预约要求、天气和交通耗时。\n"
            "标签：#旅行攻略 #自由行 #AI旅行规划 #预算旅行"
        )

    def _calendar(self, trip, itinerary) -> str:
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AITravelPlanner//CN"]
        for day in itinerary.days:
            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{trip.id}-{day.day_index}@ai-travel-planner",
                    f"DTSTART;VALUE=DATE:{str(day.date).replace('-', '')}",
                    f"SUMMARY:{trip.destination} Day {day.day_index}",
                    f"DESCRIPTION:{day.summary or ''}",
                    "END:VEVENT",
                ]
            )
        lines.append("END:VCALENDAR")
        return "\n".join(lines)

    def _pdf_bytes(self, markdown: str) -> bytes:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        buffer = BytesIO()
        pdf = canvas.Canvas(buffer)
        pdf.setFont("STSong-Light", 11)
        y = 800
        for line in markdown.splitlines():
            for chunk in wrap(line, width=70) or [""]:
                pdf.drawString(50, y, chunk)
                y -= 16
                if y < 50:
                    pdf.showPage()
                    pdf.setFont("STSong-Light", 11)
                    y = 800
        pdf.save()
        return buffer.getvalue()

    def _image_bytes(self, markdown: str) -> bytes:
        image = Image.new("RGB", (1080, 1600), "#f8fafc")
        draw = ImageDraw.Draw(image)
        font = self._font(34)
        small = self._font(24)
        y = 60
        for index, line in enumerate(markdown.splitlines()):
            if y > 1540:
                break
            current_font = font if index == 0 else small
            for chunk in wrap(line, width=32):
                draw.text((60, y), chunk, fill="#111827", font=current_font)
                y += 46 if index == 0 else 34
            y += 10
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    def _font(self, size: int):
        candidates = [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        for path in candidates:
            if Path(path).exists():
                return ImageFont.truetype(path, size=size)
        return ImageFont.load_default()
