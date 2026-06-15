from __future__ import annotations

import logging
import unittest

from app.core.security import CurrentUser
from app.schemas.agent import TravelRequirementInput
from app.services.agent import AgentService


class FakeKimiClient:
    def __init__(self, response: dict) -> None:
        self.response = response

    async def chat_json(self, *args, **kwargs) -> dict:
        return self.response


class FakeUserService:
    async def get_or_create_profile(self, user: CurrentUser) -> None:
        return None


class AgentServiceParseRequirementTests(unittest.IsolatedAsyncioTestCase):
    async def test_parse_requirement_normalizes_unstable_llm_fields(self) -> None:
        service = AgentService(db=object(), settings=object())
        service.kimi = FakeKimiClient(
            {
                "destination": "南京",
                "departure_city": "",
                "start_date": "",
                "end_date": None,
                "days": "3",
                "traveler_count": "2",
                "population": None,
                "budget_total": "",
                "preferences": None,
                "restrictions": None,
                "must_go": None,
                "avoid": None,
                "missing_fields": None,
            }
        )
        service.users = FakeUserService()

        result = await service.parse_requirement(
            CurrentUser(id="user-1", username="alice"),
            TravelRequirementInput(text="从上海出发，两个人去南京玩三天"),
        )

        self.assertEqual(result.destination, "南京")
        self.assertIsNone(result.departure_city)
        self.assertIsNone(result.start_date)
        self.assertEqual(result.days, 3)
        self.assertEqual(result.traveler_count, 2)
        self.assertIsNone(result.budget_total)
        self.assertEqual(result.population, [])
        self.assertEqual(result.preferences, [])
        self.assertEqual(result.restrictions, [])
        self.assertEqual(result.must_go, [])
        self.assertEqual(result.avoid, [])
        self.assertEqual(result.missing_fields, [])

    async def test_parse_requirement_normalizes_list_values_for_text_fields(self) -> None:
        service = AgentService(db=object(), settings=object())
        service.kimi = FakeKimiClient(
            {
                "destination": "南京",
                "departure_city": None,
                "start_date": "2024-06-20",
                "end_date": "2024-06-25",
                "days": 6,
                "traveler_count": 2,
                "population": None,
                "budget_total": None,
                "preferences": ["美食", "休闲"],
                "restrictions": None,
                "must_go": [],
                "avoid": [],
                "accommodation_preference": None,
                "food_preference": ["美食"],
                "transport_preference": None,
                "pace": ["休闲"],
                "missing_fields": [],
            }
        )
        service.users = FakeUserService()

        result = await service.parse_requirement(
            CurrentUser(id="user-1", username="alice"),
            TravelRequirementInput(text="南京美食休闲游"),
        )

        self.assertEqual(result.food_preference, "美食")
        self.assertEqual(result.pace, "休闲")

    async def test_parse_requirement_logs_full_llm_response(self) -> None:
        marker = "完整模型返回内容-marker-1234567890"
        service = AgentService(db=object(), settings=object())
        service.kimi = FakeKimiClient(
            {
                "destination": "杭州",
                "departure_city": None,
                "start_date": None,
                "end_date": None,
                "days": 2,
                "traveler_count": 1,
                "population": [],
                "budget_total": None,
                "preferences": [marker],
                "restrictions": [],
                "must_go": [],
                "avoid": [],
                "missing_fields": [],
            }
        )
        service.users = FakeUserService()

        with self.assertLogs("app.services.agent", level=logging.INFO) as logs:
            await service.parse_requirement(
                CurrentUser(id="user-1", username="alice"),
                TravelRequirementInput(text="去杭州玩两天"),
            )

        self.assertIn(marker, "\n".join(logs.output))
