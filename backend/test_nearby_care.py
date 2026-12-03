"""Check local listings and optional road ordering without contacting a provider."""

import json
import unittest
from unittest.mock import patch

import httpx

from .services import nearby_care as nearby
from .services import road_eta


class NearbyCareTests(unittest.TestCase):
    def setUp(self):
        self.request = nearby.NearbyRequest(latitude=0, longitude=0, kind="orthopedics")
        self.distance_results = nearby.NearbyResponse(facilities=[
            nearby.Facility(name="Near", kind="Orthopedics", latitude=0.01, longitude=0, distance_km=1.1),
            nearby.Facility(name="Far", kind="Orthopedics", latitude=0.02, longitude=0, distance_km=2.2),
        ])

    def test_local_directory_contains_contact_and_sources_for_new_areas(self):
        directory = nearby.local_directory()
        self.assertEqual(len(directory), 8)
        for name in ("Manipal Hospital, Whitefield", "Aster RV Hospital, JP Nagar"):
            site = next(x for x in directory if x.name == name)
            with patch.object(nearby, "fetch_facilities") as remote:
                for kind in ("emergency", "orthopedics"):
                    result = nearby.find_nearby(nearby.NearbyRequest(
                        latitude=site.latitude, longitude=site.longitude, kind=kind
                    ))
                    facility = result.facilities[0]
                    self.assertEqual(result.directory, "bengaluru")
                    self.assertEqual(facility.name, name)
                    self.assertTrue(facility.source_checked_on and facility.phone and facility.info_url)
                remote.assert_not_called()

    def test_route_estimates_reorder_the_same_candidate_list(self):
        selected = self.request.model_copy(update={"include_road_eta": True})
        with patch.object(nearby, "road_durations", return_value=[1200, 360]) as estimate:
            result = nearby.add_road_estimates(selected, self.distance_results)
        self.assertEqual(result.ranking, "road_eta")
        self.assertEqual([row.name for row in result.facilities], ["Far", "Near"])
        self.assertEqual([row.drive_seconds for row in result.facilities], [360, 1200])
        self.assertEqual([row.name for row in self.distance_results.facilities], ["Near", "Far"])
        estimate.assert_called_once_with((0, 0), [(0.01, 0), (0.02, 0)])

    def test_route_estimates_require_opt_in_and_skip_emergencies(self):
        with patch.object(nearby, "road_durations") as estimate:
            self.assertIs(nearby.add_road_estimates(self.request, self.distance_results), self.distance_results)
            emergency = self.request.model_copy(update={"kind": "emergency", "include_road_eta": True})
            self.assertIs(nearby.add_road_estimates(emergency, self.distance_results), self.distance_results)
            estimate.assert_not_called()

    def test_route_provider_failure_keeps_distance_results(self):
        selected = self.request.model_copy(update={"include_road_eta": True})
        with patch.object(nearby, "road_durations", return_value=None):
            self.assertIs(nearby.add_road_estimates(selected, self.distance_results), self.distance_results)

    def test_route_response_uses_indexes_and_rejects_missing_routes(self):
        def payload(items):
            return httpx.Response(200, content=json.dumps(items),
                                  request=httpx.Request("POST", "https://example.test/"))
        items = [
            {"originIndex": 0, "destinationIndex": 1, "condition": "ROUTE_EXISTS", "duration": "360s"},
            {"originIndex": 0, "destinationIndex": 0, "condition": "ROUTE_EXISTS", "duration": "1200.5s"},
        ]
        with patch.dict("os.environ", {"GOOGLE_ROUTES_API_KEY": "test-only"}):
            with patch.object(road_eta.httpx, "post", return_value=payload(items)) as post:
                result = road_eta.road_durations((0, 0), [(0.01, 0), (0.02, 0)])
                self.assertEqual(result, [1200.5, 360])
                self.assertEqual(post.call_args.kwargs["json"]["travelMode"], "DRIVE")
                self.assertEqual(post.call_args.kwargs["headers"]["X-Goog-FieldMask"], road_eta.FIELDS)
            with patch.object(road_eta.httpx, "post", return_value=payload(items[:1])):
                self.assertIsNone(road_eta.road_durations((0, 0), [(0.01, 0), (0.02, 0)]))
            with patch.object(road_eta.httpx, "post", side_effect=httpx.ReadTimeout("fixture")):
                self.assertIsNone(road_eta.road_durations((0, 0), [(0.01, 0)]))


if __name__ == "__main__":
    unittest.main()
