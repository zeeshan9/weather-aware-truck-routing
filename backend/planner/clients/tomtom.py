"""TomTom geocoding and truck routing."""

from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

import requests
from django.conf import settings
from django.core.cache import cache

from .errors import NotConfigured, UpstreamError

BASE_URL = "https://api.tomtom.com"
LBS_TO_KG = 0.45359237
# Assumed empty tractor + trailer. The user enters load weight; TomTom wants
# the total vehicle weight for bridge and road restrictions.
TRUCK_TARE_LBS = 35_000
ROUTE_CACHE_SECONDS = 600


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float


@dataclass(frozen=True)
class RawRoute:
    points: list[tuple[float, float]]
    length_m: float
    travel_s: int
    traffic_delay_s: int
    time_marks: list[tuple[int, float]]  # (point index, seconds from departure)


def _get(path: str, params: dict) -> dict:
    if not settings.TOMTOM_API_KEY:
        raise NotConfigured("TOMTOM_API_KEY is not set on the server.")
    # `from None` and fixed messages: requests' own errors include the URL,
    # and the URL includes the API key.
    try:
        response = requests.get(BASE_URL + path, params={**params, "key": settings.TOMTOM_API_KEY}, timeout=25)
    except requests.RequestException:
        raise UpstreamError("Could not reach TomTom. Please try again.") from None
    if response.status_code == 403:
        raise UpstreamError("TomTom rejected the API key or the daily quota is used up.")
    if response.status_code == 429:
        raise UpstreamError("TomTom is rate limiting requests. Wait a few seconds and retry.")
    if response.status_code != 200:
        raise UpstreamError(f"TomTom returned an error ({response.status_code}).")
    return response.json()


def geocode(query: str) -> Place | None:
    cache_key = "geo:" + quote(query.strip().lower(), safe="")[:200]
    if place := cache.get(cache_key):
        return place
    data = _get(f"/search/2/geocode/{quote(query, safe='')}.json", {"limit": 1, "countrySet": "US,CA,MX"})
    if not data.get("results"):
        return None
    top = data["results"][0]
    place = Place(top["address"]["freeformAddress"], top["position"]["lat"], top["position"]["lon"])
    cache.set(cache_key, place, 3600)
    return place


def _parse_route(route: dict) -> RawRoute:
    points = [(p["latitude"], p["longitude"]) for leg in route["legs"] for p in leg["points"]]
    # With one origin and one destination there is a single leg, so point
    # indexes are the same whether progress is reported per route or per leg.
    progress = route.get("progress") or [m for leg in route["legs"] for m in leg.get("progress", [])]
    summary = route["summary"]
    return RawRoute(
        points=points,
        length_m=summary["lengthInMeters"],
        travel_s=summary["travelTimeInSeconds"],
        traffic_delay_s=summary.get("trafficDelayInSeconds", 0),
        time_marks=[(m["pointIndex"], m["travelTimeInSeconds"]) for m in progress if "travelTimeInSeconds" in m],
    )


def _similar(a: RawRoute, b: RawRoute) -> bool:
    """Same road, give or take: lengths within 2% and matching intermediate points."""
    if abs(a.length_m - b.length_m) > 0.02 * a.length_m:
        return False
    for k in range(1, 10):
        lat, lon = a.points[k * (len(a.points) - 1) // 10]
        if min(abs(lat - p[0]) + abs(lon - p[1]) for p in b.points) > 0.03:  # ~2 miles
            return False
    return True


def truck_routes(origin: Place, destination: Place, depart_at: datetime, load_lbs: int, wanted: int = 3) -> list[RawRoute]:
    """Up to `wanted` distinct truck routes, timed with traffic for depart_at."""
    locations = f"{origin.lat},{origin.lon}:{destination.lat},{destination.lon}"
    cache_key = f"routes:{locations}:{depart_at:%Y%m%d%H%M}:{load_lbs}"
    if routes := cache.get(cache_key):
        return routes

    params = {
        "travelMode": "truck",
        "vehicleCommercial": "true",
        "vehicleWeight": round((load_lbs + TRUCK_TARE_LBS) * LBS_TO_KG),
        "departAt": depart_at.isoformat(timespec="seconds"),
        "traffic": "true",
        "routeRepresentation": "polyline",
        "extendedRouteRepresentation": ["travelTime", "distance"],
    }
    path = f"/routing/1/calculateRoute/{locations}/json"

    routes: list[RawRoute] = []
    # TomTom may return fewer alternatives than asked, so other route types
    # are only tried if the first request comes up short.
    for route_type in ("fastest", "eco", "shortest"):
        try:
            data = _get(path, {**params, "routeType": route_type, "maxAlternatives": wanted - 1})
        except UpstreamError:
            if routes:
                break  # keep what we have
            raise
        for candidate in map(_parse_route, data.get("routes", [])):
            if len(routes) < wanted and not any(_similar(candidate, r) for r in routes):
                routes.append(candidate)
        if len(routes) >= wanted:
            break

    if routes:
        cache.set(cache_key, routes, ROUTE_CACHE_SECONDS)
    return routes
