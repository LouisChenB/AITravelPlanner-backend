from __future__ import annotations

from app.core.security import CurrentUser
from app.infrastructure.database import Database
from app.schemas.collaboration import TripCollaborator
from app.schemas.common import PermissionLevel
from app.schemas.imports import ImportedContent
from app.schemas.trips import TripWorkspaceResponse
from app.services.budget import BudgetService
from app.services.expenses import ExpenseService
from app.services.itinerary import ItineraryService
from app.services.trips import TripService


class WorkspaceService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.trips = TripService(db)
        self.itinerary = ItineraryService(db)
        self.budget = BudgetService()

    async def get_workspace(self, user: CurrentUser, trip_id: str) -> TripWorkspaceResponse:
        trip = await self.trips.get_trip(user, trip_id, PermissionLevel.view)
        itinerary = await self.itinerary.get_trip_itinerary(trip_id)
        expenses = await ExpenseService.list_trip_expenses(self.db, trip_id)
        imports = await self._list_trip_imports(trip_id)
        collaborators = await self._list_trip_collaborators(trip_id)
        return TripWorkspaceResponse(
            trip=trip,
            itinerary=itinerary,
            expenses=expenses,
            budget=self.budget.analyze(trip, expenses, itinerary),
            imports=imports,
            collaborators=collaborators,
        )

    async def _list_trip_imports(self, trip_id: str) -> list[ImportedContent]:
        rows = await self.db.select("imported_contents", {"trip_id": trip_id}, order_by="created_at.desc")
        return [ImportedContent(**row) for row in rows]

    async def _list_trip_collaborators(self, trip_id: str) -> list[TripCollaborator]:
        rows = await self.db.select("trip_collaborators", {"trip_id": trip_id}, order_by="created_at.asc")
        return [TripCollaborator(**row) for row in rows]
