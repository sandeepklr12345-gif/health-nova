"""Find nearby care using H3 and public OpenStreetMap facility tags."""

from functools import lru_cache
from pathlib import Path
import time
from typing import Literal, NotRequired, TypedDict

import httpx
from pydantic import BaseModel, Field, HttpUrl, TypeAdapter

from .symptom_intake import CareKind


OVERPASS_URL = "https://overpass.private.coffee/api/interpreter"
LOCAL_DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "bengaluru_facilities.json"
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
    address: str | None = None
    info_url: HttpUrl | None = None


class NearbyResponse(BaseModel):
    radius_km: int = DISTANCE_LIMIT_KM
    facilities: list[Facility]
    directory: Literal["bengaluru", "openstreetmap", "local_only"] = "openstreetmap"


class FacilityRecord(TypedDict):
    name: str
    tags: dict
    coords: tuple[float, float]
    address: NotRequired[str]
    info_url: NotRequired[HttpUrl]


class LocalFacility(BaseModel):
    name: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    address: str
    emergency_url: HttpUrl
    orthopedics_url: HttpUrl
    location_source_url: HttpUrl


@lru_cache(maxsize=1)
def local_directory() -> tuple[LocalFacility, ...]:
    return tuple(TypeAdapter(list[LocalFacility]).validate_json(LOCAL_DIRECTORY.read_bytes()))


def local_records(kind: CareKind) -> list[FacilityRecord]:
    return [
        {
            "name": site.name,
            "tags": {"amenity": "hospital", "emergency": "yes", "healthcare:speciality": "orthopaedics"},
            "coords": (site.latitude, site.longitude),
            "address": site.address,
            "info_url": site.emergency_url if kind == "emergency" else site.orthopedics_url,
        }
        for site in local_directory()
    ]


class NearbyUnavailable(RuntimeError):
    pass


def make_query(latitude: float, longitude: float, kind: CareKind) -> str:
    around = f"(around:{LOOKUP_RADIUS_METERS},{latitude:.5f},{longitude:.5f})"
    if kind == "emergency":
        selectors = (
            '["amenity"="hospital"]["emergency"="yes"]',
            '["healthcare"="hospital"]["emergency"="yes"]',
            '["healthcare"="emergency_ward"]',
            '["healthcare:speciality"~"(^|;)emergency(;|$)",i]',
        )
    elif kind in {"orthopedics", "orthopedics_hospital"}:
        selectors = ('["healthcare:speciality"~"orthop(a)?ed",i]',)
    else:
        selectors = ('["amenity"="hospital"]', '["healthcare"="hospital"]')
    statements = "".join(f"nwr{selector}{around};" for selector in selectors)
    return f"[out:json][timeout:5];({statements});out center;"


@lru_cache(maxsize=128)
def fetch_facilities(area_cell: str, kind: CareKind, time_bucket: int) -> tuple[FacilityRecord, ...]:
    import h3

    try:
        response = httpx.post(
            OVERPASS_URL,
            data={"data": make_query(*h3.cell_to_latlng(area_cell), kind)},
            headers={"User-Agent": "HealthNova/1.0 (nearby care demo)"},
            timeout=httpx.Timeout(7.0, connect=3.0),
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


def find_nearby(search: NearbyRequest, *, allow_external: bool = True) -> NearbyResponse:
    try:
        import h3
    except ModuleNotFoundError as exc:
        raise NearbyUnavailable("The nearby care finder is not installed on this server.") from exc

    location = (search.latitude, search.longitude)
    origin = h3.latlng_to_cell(*location, SEARCH_RESOLUTION)
    neighbors = set(h3.grid_disk(origin, NEIGHBOR_RINGS))
    facilities = rank_facilities(local_records(search.kind), location, neighbors, search.kind)
    if facilities:
        return NearbyResponse(facilities=facilities, directory="bengaluru")
    if not allow_external:
        return NearbyResponse(facilities=[], directory="local_only")

    area = h3.latlng_to_cell(*location, AREA_RESOLUTION)
    rows = fetch_facilities(area, search.kind, int(time.monotonic()) // CACHE_SECONDS)
    return NearbyResponse(facilities=rank_facilities(rows, location, neighbors, search.kind))


def rank_facilities(
    rows: list[FacilityRecord] | tuple[FacilityRecord, ...],
    location: tuple[float, float],
    neighbors: set[str],
    kind: CareKind,
) -> list[Facility]:
    import h3

    matches = []
    for row in rows:
        label = match_facility(row["tags"], kind)
        coords = row["coords"]
        if label is None or h3.latlng_to_cell(*coords, SEARCH_RESOLUTION) not in neighbors:
            continue
        distance = h3.great_circle_distance(location, coords, unit="km")
        if distance <= DISTANCE_LIMIT_KM:
            matches.append((distance, row["name"], label, row))

    facilities = []
    for distance, name, label, row in sorted(matches, key=lambda match: (match[0], match[1])):
        coords = row["coords"]
        if any(
            item.name.casefold() == name.casefold()
            and h3.great_circle_distance((item.latitude, item.longitude), coords, unit="km") <= 0.15
            for item in facilities
        ):
            continue
        facilities.append(Facility(
            name=name, kind=label, latitude=coords[0], longitude=coords[1],
            distance_km=round(distance, 2),
            address=row.get("address"), info_url=row.get("info_url"),
        ))
        if len(facilities) == RESULT_LIMIT:
            break
    return facilities
