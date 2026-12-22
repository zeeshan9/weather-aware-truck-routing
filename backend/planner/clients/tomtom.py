"""TomTom geocoding and truck routing."""

import re
from concurrent.futures import ThreadPoolExecutor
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
CITY_AND_STATE = re.compile(r"^[^,\d]+,\s*([A-Za-z]{2})$")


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


def _get(path: str, params: dict, timeout: int = 20) -> dict:
    if not settings.TOMTOM_API_KEY:
        raise NotConfigured("TOMTOM_API_KEY is not set on the server.")
    # `from None` and fixed messages: requests' own errors include the URL,
    # and the URL includes the API key.
    try:
        response = requests.get(BASE_URL + path, params={**params, "key": settings.TOMTOM_API_KEY}, timeout=timeout)
    except requests.RequestException:
        raise UpstreamError("Could not reach TomTom. Please try again.") from None
    if response.status_code == 403:
        raise UpstreamError("TomTom rejected the API key or the daily quota is used up.")
    if response.status_code == 429:
        raise UpstreamError("TomTom is rate limiting requests. Wait a few seconds and retry.")
    if response.status_code != 200:
        raise UpstreamError(f"TomTom returned an error ({response.status_code}).")
    return response.json()


def _best_match(query: str) -> dict | None:
    """The top search hit, except that "City, ST" must resolve to that city.

    A plain search ranks "Cheyenne, WY" as Cheyenne *Way*, a street in Ontario.
    """
    path = f"/search/2/geocode/{quote(query, safe='')}.json"
    params = {"limit": 5, "countrySet": "US,CA,MX"}
    if match := CITY_AND_STATE.match(query):
        state = match.group(1).upper()
        for result in _get(path, {**params, "entityTypeSet": "Municipality"}).get("results", []):
            if result["address"].get("countrySubdivision") == state:
                return result
    results = _get(path, params).get("results")
    return results[0] if results else None


def geocode(query: str) -> Place | None:
    cache_key = "geo:" + quote(query.strip().lower(), safe="")[:200]
    if place := cache.get(cache_key):
        return place
    top = _best_match(query.strip())
    if top is None:
        return None
    place = Place(top["address"]["freeformAddress"], top["position"]["lat"], top["position"]["lon"])
    cache.set(cache_key, place, 3600)
    return place


def decode_polyline(encoded: str, precision: int) -> list[tuple[float, float]]:
    """Google's encoded polyline format: deltas packed five bits per character."""
    values, value, shift = [], 0, 0
    for char in encoded:
        chunk = ord(char) - 63
        value |= (chunk & 0x1F) << shift
        shift += 5
        if chunk < 0x20:  # last chunk of this number
            values.append(~(value >> 1) if value & 1 else value >> 1)
            value, shift = 0, 0

    scale = 10**precision
    lat = lon = 0
    points = []
    for dlat, dlon in zip(values[::2], values[1::2]):
        lat, lon = lat + dlat, lon + dlon
        points.append((lat / scale, lon / scale))
    return points


def _parse_route(route: dict) -> RawRoute:
    points = [
        point
        for leg in route["legs"]
        for point in decode_polyline(leg["encodedPolyline"], leg["encodedPolylinePrecision"])
    ]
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
        # A tenth of the size of a plain point list, which matters on long trips.
        "routeRepresentation": "encodedPolyline",
        "extendedRouteRepresentation": "travelTime",
    }
    path = f"/routing/1/calculateRoute/{locations}/json"

    def request(route_type: str) -> list[RawRoute]:
        query = {**params, "routeType": route_type, "maxAlternatives": wanted - 1}
        # Cross-country truck routes can take TomTom half a minute.
        return [_parse_route(r) for r in _get(path, query, timeout=60).get("routes", [])]

    routes: list[RawRoute] = []

    def keep(candidates: list[RawRoute]) -> None:
        for candidate in candidates:
            if len(routes) < wanted and not any(_similar(candidate, r) for r in routes):
                routes.append(candidate)

    # TomTom may return fewer alternatives than asked, so "eco" is requested at
    # the same time as "fastest", and "shortest" only if both fall short.
    with ThreadPoolExecutor(max_workers=2) as pool:
        fastest, eco = pool.submit(request, "fastest"), pool.submit(request, "eco")
        keep(fastest.result())  # a failure here is a real failure
        for extra in (eco.result, lambda: request("shortest")):
            if len(routes) >= wanted:
                break
            try:
                keep(extra())
            except UpstreamError:
                pass  # keep what we have

    if routes:
        cache.set(cache_key, routes, ROUTE_CACHE_SECONDS)
    return routes
