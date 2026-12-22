"""Turns a trip request into scored, ranked routes plus heatmap data."""

from datetime import datetime, timedelta, timezone

from .clients import openmeteo, tomtom
from .domain.forecast import HOUR, ForecastUnavailable, HourlyForecast
from .domain.geo import METERS_PER_MILE, Checkpoint, Path, build_path, corridor_grid, sample_path
from .domain.ranking import RouteStats, explain, rank, summarize
from .domain.risk import Level, assess

SLIDER_HOURS = 48
MAX_GEOMETRY_POINTS = 1500
# Open-Meteo forecasts 16 days ahead; this leaves room for a long trip.
MAX_DAYS_AHEAD = 10


class PlanError(Exception):
    """The request cannot be planned; the message is for the user."""


def _iso(unix_time: float) -> str:
    return datetime.fromtimestamp(unix_time, timezone.utc).isoformat(timespec="seconds")


def _thin(points: list[tuple[float, float]]) -> list[list[float]]:
    """GeoJSON [lon, lat] pairs, few enough for a smooth map."""
    step = max(1, len(points) // MAX_GEOMETRY_POINTS)
    thinned = points[::step]
    if thinned[-1] != points[-1]:
        thinned.append(points[-1])
    return [[round(lon, 5), round(lat, 5)] for lat, lon in thinned]


def _place(query: str, label: str) -> tomtom.Place:
    place = tomtom.geocode(query)
    if place is None:
        raise PlanError(f"Could not find the {label} “{query}”. Try adding a city and state.")
    return place


def _checkpoint_json(checkpoint: Checkpoint, departure: float, forecast: HourlyForecast, load_lbs: int):
    eta = departure + checkpoint.seconds
    conditions = forecast.at(eta)
    assessment = assess(conditions, load_lbs)
    return assessment.level, {
        "lat": round(checkpoint.position[0], 5),
        "lon": round(checkpoint.position[1], 5),
        "mile": round(checkpoint.mile, 1),
        "eta": _iso(eta),
        "level": int(assessment.level),
        "reasons": list(assessment.reasons),
        "windMph": round(conditions.wind_mph, 1),
        "gustMph": round(conditions.gust_mph, 1),
        "rainInHr": round(conditions.rain_in_hr, 3),
        "snowInHr": round(conditions.snow_in_hr, 2),
    }


def _score_route(route_id, raw: tomtom.RawRoute, path: Path, checkpoints, forecasts, departure, load_lbs):
    segments, rows = [], []
    for checkpoint in checkpoints:
        forecast = forecasts[openmeteo.snap(checkpoint.position)]
        level, row = _checkpoint_json(checkpoint, departure, forecast, load_lbs)
        segments.append((checkpoint.covers_miles, level))
        rows.append(row)
    stats = summarize(route_id, segments, raw.travel_s)
    body = {
        "id": route_id,
        "distanceMiles": round(path.total_miles, 1),
        "travelSeconds": raw.travel_s,
        "trafficDelaySeconds": raw.traffic_delay_s,
        "arrival": _iso(departure + raw.travel_s),
        "averageRisk": round(stats.average_risk, 2),
        "worstLevel": int(stats.worst_level),
        "milesByLevel": [round(stats.miles_by_level[level], 1) for level in Level],
        "checkpoints": rows,
        "geometry": _thin(raw.points),
    }
    return stats, body


def _heatmap(grid, spacing, forecasts, departure: float, load_lbs: int) -> dict:
    """Risk level at every grid point for each slider hour after departure."""
    points = []
    for location in grid:
        forecast = forecasts[openmeteo.snap(location)]
        levels = [int(assess(forecast.at(departure + h * HOUR), load_lbs).level) for h in range(SLIDER_HOURS + 1)]
        points.append({"lat": location[0], "lon": location[1], "levels": levels})
    return {"start": _iso(departure), "spacingMiles": round(spacing, 1), "points": points}


def plan_trip(origin: str, destination: str, depart_at: datetime, load_lbs: int, interval_miles: int) -> dict:
    now = datetime.now(timezone.utc)
    if depart_at < now - timedelta(minutes=15):
        raise PlanError("Departure time is in the past.")
    if depart_at > now + timedelta(days=MAX_DAYS_AHEAD):
        raise PlanError(f"Departure must be within {MAX_DAYS_AHEAD} days so a forecast exists.")
    depart_at = max(depart_at, now + timedelta(minutes=1))  # the router rejects past times

    start = _place(origin, "origin")
    end = _place(destination, "destination")
    raw_routes = tomtom.truck_routes(start, end, depart_at, load_lbs)
    if not raw_routes:
        raise PlanError("No truck route was found between those locations.")

    paths = [build_path(r.points, r.length_m, r.travel_s, r.time_marks) for r in raw_routes]
    samples = [sample_path(p, interval_miles) for p in paths]
    grid, spacing = corridor_grid(paths)

    # One forecast window covering the slider and the latest arrival, fetched
    # once for every checkpoint and grid point.
    departure = depart_at.timestamp()
    last_needed = departure + max(SLIDER_HOURS * HOUR, max(r.travel_s for r in raw_routes))
    window_start = int(departure // HOUR * HOUR)
    window_end = int(last_needed // HOUR * HOUR) + 2 * HOUR
    locations = [c.position for checkpoints in samples for c in checkpoints] + grid
    forecasts = openmeteo.forecasts_for(locations, window_start, window_end)

    try:
        scored: list[tuple[RouteStats, dict]] = [
            _score_route(f"route-{i + 1}", raw, path, checkpoints, forecasts, departure, load_lbs)
            for i, (raw, path, checkpoints) in enumerate(zip(raw_routes, paths, samples))
        ]
        heatmap = _heatmap(grid, spacing, forecasts, departure, load_lbs)
    except ForecastUnavailable as error:
        raise PlanError(f"{error}. Try an earlier departure.") from None

    ranked = rank([stats for stats, _ in scored])
    bodies = {body["id"]: body for _, body in scored}
    routes = [bodies[stats.route_id] for stats in ranked]
    for position, route in enumerate(routes, start=1):
        route["rank"] = position

    do_not_travel = ranked[0].miles_by_level[Level.NO_TRAVEL] > 0
    warnings = []
    if len(routes) < 3:
        warnings.append(f"Only {len(routes)} distinct truck route(s) exist for this trip.")
    return {
        "origin": {"label": start.label, "lat": start.lat, "lon": start.lon},
        "destination": {"label": end.label, "lat": end.lat, "lon": end.lon},
        "departAt": _iso(departure),
        "loadLbs": load_lbs,
        "intervalMiles": interval_miles,
        "routes": routes,
        "recommendation": {
            "routeId": ranked[0].route_id,
            "reason": explain(ranked),
            "doNotTravel": do_not_travel,
        },
        "heatmap": heatmap,
        "warnings": warnings,
    }
