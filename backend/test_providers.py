"""Provider parsing and fallback tests; all HTTP calls are mocked."""

import json
import unittest
from unittest.mock import patch

import h3
import httpx

from .services import nearby_care as nearby
from .utils import groq_ranking as groq


def response(payload):
    return httpx.Response(200, json=payload, request=httpx.Request("POST", "https://example.test"))


class ProviderTests(unittest.TestCase):
    def test_groq_accepts_only_complete_known_card_order(self):
        cards = {"rest": "Rest", "water": "Water"}
        for order, expected in [(["water", "rest"], ["water", "rest"]),
                                (["rest", "rest"], list(cards)),
                                (["unknown", "rest"], list(cards)),
                                ([{}], list(cards))]:
            payload = {"choices": [{"message": {"content": json.dumps({"order": order})}}]}
            with patch.dict("os.environ", {"GROQ_API_KEY": "fixture-only"}), patch.object(
                groq.httpx, "post", return_value=response(payload)
            ):
                self.assertEqual(groq.rank_cards(cards), expected)

    def test_groq_timeout_and_malformed_response_fall_back(self):
        cards = {"rest": "Rest"}
        with patch.dict("os.environ", {"GROQ_API_KEY": "fixture-only"}):
            for payload in (None, [], {}, {"choices": []}):
                with patch.object(groq.httpx, "post", return_value=response(payload)):
                    self.assertEqual(groq.rank_cards(cards), list(cards))
            with patch.object(groq.httpx, "post", side_effect=httpx.ReadTimeout("fixture")):
                self.assertEqual(groq.rank_cards(cards), list(cards))

    def test_overpass_rejects_incomplete_or_malformed_payload(self):
        for payload in (None, [], {}, {"elements": {}}, {"elements": [], "remark": "timeout"}):
            nearby.fetch_facilities.cache_clear()
            with patch.object(nearby.httpx, "post", return_value=response(payload)):
                with self.assertRaises(nearby.NearbyUnavailable):
                    nearby.fetch_facilities(h3.latlng_to_cell(0, 0, 7), "hospital", 0)

    def test_overpass_cache_reuses_area_not_exact_location(self):
        nearby.fetch_facilities.cache_clear()
        self.addCleanup(nearby.fetch_facilities.cache_clear)
        with patch.object(nearby.httpx, "post", return_value=response({"elements": []})) as post:
            for _ in range(2):
                nearby.fetch_facilities(h3.latlng_to_cell(0, 0, 7), "hospital", 0)
            post.assert_called_once()

    def test_ranking_deduplicates_filters_specialty_and_distance(self):
        rows = [
            {"name": "Nearby", "coords": (0.01, 0), "tags": {"amenity": "hospital", "emergency": "yes"}},
            {"name": "Nearby", "coords": (0.0101, 0), "tags": {"amenity": "hospital", "emergency": "yes"}},
            {"name": "Not emergency", "coords": (0, 0), "tags": {"amenity": "hospital"}},
            {"name": "Outside radius", "coords": (0.07, 0), "tags": {"amenity": "hospital", "emergency": "yes"}},
        ]
        cells = {h3.latlng_to_cell(*row["coords"], nearby.SEARCH_RESOLUTION) for row in rows}
        result = nearby.rank_facilities(rows, (0, 0), cells, "emergency")
        self.assertEqual([facility.name for facility in result], ["Nearby"])


if __name__ == "__main__":
    unittest.main()
