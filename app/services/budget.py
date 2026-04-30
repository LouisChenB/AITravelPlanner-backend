from __future__ import annotations

from collections import defaultdict

from app.schemas.expenses import (
    BudgetAnalysisResponse,
    BudgetCategoryAnalysis,
    Expense,
    ExpenseCategory,
)
from app.schemas.itinerary import ItineraryResponse
from app.schemas.trips import Trip

CATEGORY_WEIGHTS = {
    ExpenseCategory.transport: 0.18,
    ExpenseCategory.accommodation: 0.32,
    ExpenseCategory.food: 0.25,
    ExpenseCategory.ticket: 0.12,
    ExpenseCategory.shopping: 0.08,
    ExpenseCategory.other: 0.05,
}


class BudgetService:
    def estimate_from_itinerary(self, trip: Trip, itinerary: ItineraryResponse | None = None) -> dict:
        days = (trip.end_date - trip.start_date).days + 1
        base_total = trip.budget_total or max(1200.0, days * trip.traveler_count * 550.0)
        item_total = 0.0
        if itinerary:
            for day in itinerary.days:
                item_total += sum(item.estimated_cost or 0 for item in day.items)
        total = max(base_total, item_total)
        categories = {
            category.value: round(total * weight, 2)
            for category, weight in CATEGORY_WEIGHTS.items()
        }
        return {
            "total": round(total, 2),
            "per_person": round(total / trip.traveler_count, 2),
            "per_day": round(total / days, 2),
            "categories": categories,
        }

    def analyze(self, trip: Trip, expenses: list[Expense], itinerary: ItineraryResponse | None = None) -> BudgetAnalysisResponse:
        budget = self.estimate_from_itinerary(trip, itinerary)
        actual_by_category: dict[ExpenseCategory, float] = defaultdict(float)
        for expense in expenses:
            actual_by_category[expense.category] += expense.amount
        categories: list[BudgetCategoryAnalysis] = []
        for category in ExpenseCategory:
            category_budget = float(budget["categories"].get(category.value, 0))
            actual = round(actual_by_category[category], 2)
            remaining = round(category_budget - actual, 2)
            categories.append(
                BudgetCategoryAnalysis(
                    category=category,
                    budget=category_budget,
                    actual=actual,
                    remaining=remaining,
                    used_ratio=round(actual / category_budget, 4) if category_budget else 0,
                )
            )
        actual_total = round(sum(expense.amount for expense in expenses), 2)
        total_budget = float(budget["total"])
        suggestions = self._suggestions(categories, total_budget, actual_total)
        return BudgetAnalysisResponse(
            trip_id=trip.id,
            total_budget=total_budget,
            actual_total=actual_total,
            remaining_total=round(total_budget - actual_total, 2),
            used_ratio=round(actual_total / total_budget, 4) if total_budget else 0,
            over_budget=actual_total > total_budget,
            categories=categories,
            suggestions=suggestions,
        )

    def _suggestions(
        self,
        categories: list[BudgetCategoryAnalysis],
        total_budget: float,
        actual_total: float,
    ) -> list[str]:
        suggestions: list[str] = []
        if actual_total > total_budget:
            suggestions.append("总支出已超过预算，建议优先检查住宿、餐饮和打车支出。")
        for item in categories:
            if item.used_ratio > 1:
                suggestions.append(f"{item.category.value} 已超预算 {abs(item.remaining):.2f} 元。")
            elif item.used_ratio > 0.8:
                suggestions.append(f"{item.category.value} 已使用 {item.used_ratio:.0%}，后续需控制。")
        if not suggestions:
            suggestions.append("当前费用在预算范围内，可以继续按计划执行。")
        return suggestions
