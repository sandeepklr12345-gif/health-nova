"""Regression checks for the follow-up and guest API decisions."""

import unittest
from unittest.mock import patch

from fastapi import Response
from starlette.requests import Request

from .app import chat, nearby_care
from .services.nearby_care import NearbyRequest, NearbyResponse
from .services.symptom_intake import SymptomIntake


def guest_request(path):
    return Request({
        "type": "http", "scheme": "http", "path": path, "http_version": "1.1",
        "method": "POST", "headers": [], "server": ("127.0.0.1", 8000),
    })


class GuestCareTests(unittest.TestCase):
    def route(self, message, **fields):
        return chat(
            SymptomIntake(message=message, **fields), guest_request("/chat"), Response()
        )

    def test_guest_home_care_uses_local_cards(self):
        with patch("backend.services.care_flow.rank_cards") as remote:
            pending = self.route("Mild runny nose")
            self.assertEqual(pending.follow_up.id, "mild_adult")
            result = self.route("Mild runny nose", answers={"mild_adult": "yes"})
            self.assertEqual(result.status, "self_care")
            self.assertTrue(result.recommendations)
            remote.assert_not_called()

    def test_unclear_warning_can_be_confirmed_or_escalated(self):
        message = "Maybe chest pain"
        self.assertEqual(self.route(message).follow_up.id, "warning_now")
        for response in ("yes", "unsure"):
            self.assertEqual(self.route(message, answers={"warning_now": response}).status, "urgent")

    def test_negative_answer_cannot_override_clear_warning(self):
        result = self.route("I cannot breathe", answers={"warning_now": "no"})
        self.assertEqual(result.status, "urgent")
        self.assertIsNone(result.follow_up)
        self.assertTrue(result.reason)

    def test_cleared_ambiguous_warning_allows_supported_flow(self):
        result = self.route(
            "No chest pain. Mild runny nose.", severity="mild_adult",
            answers={"warning_now": "no"},
        )
        self.assertEqual(result.status, "self_care")

    def test_injury_answer_can_request_urgent_assessment(self):
        message = "I twisted my ankle and it hurts"
        self.assertEqual(self.route(message).follow_up.id, "injury_function")
        result = self.route(message, answers={"injury_function": "no"})
        self.assertEqual((result.status, result.care_kind), ("seek_care", "emergency"))

    def test_guests_use_built_in_directory_only(self):
        with (
            patch("backend.app.find_nearby", return_value=NearbyResponse(facilities=[])) as finder,
            patch("backend.app.add_road_estimates") as estimates,
        ):
            search = NearbyRequest(latitude=0, longitude=0, kind="hospital", include_road_eta=True)
            nearby_care(search, guest_request("/care/nearby"), Response())
            finder.assert_called_once_with(search, allow_external=False)
            estimates.assert_not_called()


if __name__ == "__main__":
    unittest.main()
