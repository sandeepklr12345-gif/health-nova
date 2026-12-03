"""Find nearby care using H3 and public OpenStreetMap facility tags."""

from functools import lru_cache
import time
from typing import Literal, TypedDict

import httpx
from pydantic import BaseModel, Field

from .symptom_intake import CareKind


OVERPASS_URL = "https://overpass.private.coffee/api/interpreter"
AREA_RESOLUTION = 7
SEARCH_RESOLUTION = 8
NEIGHBOR_RINGS = 10
DISTANCE_LIMIT_KM = 7
RESULT_LIMIT = 5
LOOKUP_RADIUS_METERS = 9500
CACHE_SECONDS = 600
ORTHOPEDICS = {"orthopaedics", "orthopedics", "orthopaedic", "orthopedic", "orthopaedic_surgery", "orthopedic_surgery"}
FacilityKind = Literal["Emergency department", "Orthopedics", "Hospital"]


class NearbyRequest(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    kind: CareKind


class Facility(BaseModel):
    name: str
    kind: FacilityKind
    latitude: float
    longitude: float
    distance_km: float


class NearbyResponse(BaseModel):
    radius_km: int = DISTANCE_LIMIT_KM
    facilities: list[Facility]


class FacilityRecord(TypedDict):
    name: str
    tags: dict
    coords: tuple[float, float]


class NearbyUnavailable(RuntimeError):
    pass


def make_query(latitude: float, longitude: float) -> str:
    around = f"(around:{LOOKUP_RADIUS_METERS},{latitude:.5f},{longitude:.5f})"
    return (
        "[out:json][timeout:8];("
        f'nwr["amenity"="hospital"]{around};'
        f'nwr["healthcare"~"^(hospital|emergency_ward)$"]{around};'
        f'nwr["healthcare:speciality"~"orthop(a)?ed|(^|;)emergency(;|$)",i]{around};'
        ");out center;"
    )


@lru_cache(maxsize=128)
def fetch_facilities(area_cell: str, time_bucket: int) -> tuple[FacilityRecord, ...]:
    import h3

    try:
        response = httpx.post(
            OVERPASS_URL,
            data={"data": make_query(*h3.cell_to_latlng(area_cell))},
            headers={"User-Agent": "HealthNova/1.0 (nearby care demo)"},
            timeout=11.0,
        )
        response.raise_for_status()
        payload = response.json()
        elements = payload["elements"]
        if payload.get("remark") or not isinstance(elements, list):
            raise ValueError("Incomplete facility response")
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise NearbyUnavailable("The nearby care directory is temporarily unavailable.") from exc

    records = []
    for item in elements:
        if not isinstance(item, dict):
            continue
        tags = item.get("tags", {})
        point = item.get("center", item)
        if not isinstance(tags, dict) or not isinstance(point, dict):
            continue
        name = tags.get("name:en") or tags.get("name")
        lat, lon = point.get("lat"), point.get("lon")
        if (
            isinstance(name, str) and name.strip()
            and isinstance(lat, (int, float)) and -90 <= lat <= 90
            and isinstance(lon, (int, float)) and -180 <= lon <= 180
        ):
            records.append({"name": name.strip(), "tags": tags, "coords": (lat, lon)})
    return tuple(records)


def match_facility(tags: dict, kind: CareKind) -> FacilityKind | None:
    hospital = tags.get("amenity") == "hospital" or tags.get("healthcare") == "hospital"
    specialties = {part.strip().casefold() for part in str(tags.get("healthcare:speciality", "")).split(";")}
    emergency = tags.get("emergency") != "no" and (
        (hospital and tags.get("emergency") == "yes")
        or tags.get("healthcare") == "emergency_ward"
        or "emergency" in specialties
    )
    if kind == "emergency" and emergency:
        return "Emergency department"
    if kind in {"orthopedics", "orthopedics_hospital"} and specialties.intersection(ORTHOPEDICS):
        if kind == "orthopedics" or hospital:
            return "Orthopedics"
    if kind == "hospital" and hospital:
        return "Hospital"
    return None


def find_nearby(search: NearbyRequest) -> NearbyResponse:
    try:
        import h3
    except ModuleNotFoundError as exc:
        raise NearbyUnavailable("The nearby care finder is not installed on this server.") from exc

    location = (search.latitude, search.longitude)
    area = h3.latlng_to_cell(*location, AREA_RESOLUTION)
    origin = h3.latlng_to_cell(*location, SEARCH_RESOLUTION)
    neighbors = set(h3.grid_disk(origin, NEIGHBOR_RINGS))
    rows = fetch_facilities(area, int(time.monotonic()) // CACHE_SECONDS)
    matches = []
    for row in rows:
        label = match_facility(row["tags"], search.kind)
        coords = row["coords"]
        if label is None or h3.latlng_to_cell(*coords, SEARCH_RESOLUTION) not in neighbors:
            continue
        distance = h3.great_circle_distance(location, coords, unit="km")
        if distance <= DISTANCE_LIMIT_KM:
            matches.append((distance, row["name"], label, coords))

    facilities = []
    for distance, name, label, coords in sorted(matches):
        if any(
            item.name.casefold() == name.casefold()
            and h3.great_circle_distance((item.latitude, item.longitude), coords, unit="km") <= 0.15
            for item in facilities
        ):
            continue
        facilities.append(Facility(
            name=name, kind=label, latitude=coords[0], longitude=coords[1],
            distance_km=round(distance, 2),
        ))
        if len(facilities) == RESULT_LIMIT:
            break
    return NearbyResponse(facilities=facilities)
