"""Route recommendation: compare routes criterion by criterion, in order."""

from dataclasses import dataclass

from .risk import Level


@dataclass(frozen=True)
class RouteStats:
    route_id: str
    miles_by_level: dict[Level, float]
    average_risk: float  # distance-weighted, 0 (Low) .. 4 (No Travel)
    travel_seconds: int

    @property
    def worst_level(self) -> Level:
        return max((lvl for lvl, mi in self.miles_by_level.items() if mi > 0), default=Level.LOW)


def summarize(route_id: str, segments: list[tuple[float, Level]], travel_seconds: int) -> RouteStats:
    """segments: (miles represented by a checkpoint, its risk level)."""
    miles = {level: 0.0 for level in Level}
    for length, level in segments:
        miles[level] += length
    total = sum(miles.values())
    average = sum(level * mi for level, mi in miles.items()) / total if total else 0.0
    return RouteStats(route_id, miles, average, travel_seconds)


# (label, key). Lower is better; a later criterion only breaks ties in earlier ones.
# Values are rounded so that float noise cannot decide a comparison.
CRITERIA = (
    # Not in the spec's list, but a route the driver must not take can never
    # outrank one they can, so it is compared first.
    ("No Travel miles", lambda s: round(s.miles_by_level[Level.NO_TRAVEL])),
    ("Severe miles", lambda s: round(s.miles_by_level[Level.SEVERE])),
    ("High miles", lambda s: round(s.miles_by_level[Level.HIGH])),
    ("average risk", lambda s: round(s.average_risk, 2)),
    ("travel time", lambda s: s.travel_seconds),
)


def _sort_key(stats: RouteStats):
    return tuple(key(stats) for _, key in CRITERIA)


def rank(routes: list[RouteStats]) -> list[RouteStats]:
    return sorted(routes, key=_sort_key)


def explain(ranked: list[RouteStats]) -> str:
    """Say which criterion put the first route ahead of the second."""
    if len(ranked) < 2:
        return "Only one route is available."
    best, runner_up = ranked[0], ranked[1]
    for label, key in CRITERIA:
        a, b = key(best), key(runner_up)
        if a == b:
            continue
        if label == "travel time":
            return f"Weather is equal; it is {round((b - a) / 60)} min faster than the next best route."
        if label == "average risk":
            return f"Ties the next best route on Severe and High miles, with lower average risk ({a:.2f} vs {b:.2f})."
        return f"Fewest {label} ({a} vs {b} on the next best route)."
    return "Routes are equivalent on weather and travel time."
