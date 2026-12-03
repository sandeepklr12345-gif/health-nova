"""Optional Google Maps driving estimates for the current shortlist."""

import os
import re

import httpx


URL = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
FIELDS = "originIndex,destinationIndex,duration,condition,status"


def road_eta_enabled() -> bool:
    return bool(os.getenv("GOOGLE_ROUTES_API_KEY", "").strip())


def road_durations(
    origin: tuple[float, float], destinations: list[tuple[float, float]]
) -> list[float] | None:
    key = os.getenv("GOOGLE_ROUTES_API_KEY", "").strip()
    if not key or not destinations:
        return None

    def waypoint(point: tuple[float, float]) -> dict:
        return {"waypoint": {"location": {"latLng": {
            "latitude": point[0], "longitude": point[1],
        }}}}

    try:
        response = httpx.post(
            URL,
            headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELDS},
            json={
                "origins": [waypoint(origin)],
                "destinations": [waypoint(point) for point in destinations],
                "travelMode": "DRIVE",
                "routingPreference": "TRAFFIC_AWARE",
            },
            timeout=httpx.Timeout(5, connect=2),
        )
        response.raise_for_status()
        elements = response.json()
        if not isinstance(elements, list):
            return None
    except (httpx.HTTPError, ValueError, TypeError):
        return None

    durations = {}
    for item in elements:
        if not isinstance(item, dict) or item.get("originIndex", 0) != 0:
            continue
        if item.get("condition") != "ROUTE_EXISTS":
            continue
        status = item.get("status", {})
        if not isinstance(status, dict) or status.get("code", 0):
            continue
        index = item.get("destinationIndex", 0)
        duration = item.get("duration")
        if (
            type(index) is int and 0 <= index < len(destinations)
            and isinstance(duration, str)
            and re.fullmatch(r"\d{1,8}(?:\.\d{1,9})?s", duration)
        ):
            durations[index] = float(duration[:-1])
    if len(durations) != len(destinations):
        return None
    return [durations[index] for index in range(len(destinations))]
