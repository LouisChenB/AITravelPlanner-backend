from __future__ import annotations

from datetime import date

from app.schemas.expenses import Expense, ExpenseCategory
from app.schemas.itinerary import ItineraryResponse
from app.schemas.trips import Trip, TripStatus
from app.services.budget import BudgetService


def test_budget_analysis_detects_food_overspend() -> None:
    trip = Trip(
        id="trip-1",
        owner_id="user-1",
        title="成都旅行",
        destination="成都",
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 2),
        traveler_count=2,
        budget_total=1000,
        status=TripStatus.planning,
    )
    itinerary = ItineraryResponse(trip_id="trip-1", days=[])
    expenses = [
        Expense(
            id="expense-1",
            trip_id="trip-1",
            user_id="user-1",
            amount=400,
            category=ExpenseCategory.food,
            paid_by="user-1",
            participants=["user-1", "user-2"],
        )
    ]

    analysis = BudgetService().analyze(trip, expenses, itinerary)

    assert analysis.actual_total == 400
    assert any(item.category == ExpenseCategory.food and item.used_ratio > 1 for item in analysis.categories)
    assert analysis.suggestions
