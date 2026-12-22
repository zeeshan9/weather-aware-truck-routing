"""Geometry along a route: distances, ETAs, checkpoints and the heatmap grid."""

import math
from bisect import bisect_left
from dataclasses import dataclass

METERS_PER_MILE = 1609.344
EARTH_RADIUS_M = 6_371_008.8
MILES_PER_DEG_LAT = 69.0

LatLon = tuple[float, float]


def haversine_m(a: LatLon, b: LatLon) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def interpolate(x: float, xs: list[float], ys: list[float]) -> float:
    """Piecewise-linear interpolation; xs must be ascending."""
    i = bisect_left(xs, x)
    if i <= 0:
        return ys[0]
    if i >= len(xs):
        return ys[-1]
    span = xs[i] - xs[i - 1]
    t = (x - xs[i - 1]) / span if span else 0.0
    return ys[i - 1] + t * (ys[i] - ys[i - 1])


@dataclass(frozen=True)
class Path:
    """A route polyline with cumulative distance and drive time at every vertex."""

    points: list[LatLon]
    meters: list[float]
    seconds: list[float]

    @property
    def total_miles(self) -> float:
        return self.meters[-1] / METERS_PER_MILE

    def position(self, miles: float) -> LatLon:
        m = miles * METERS_PER_MILE
        lat = interpolate(m, self.meters, [p[0] for p in self.points])
        lon = interpolate(m, self.meters, [p[1] for p in self.points])
        return lat, lon

    def seconds_at(self, miles: float) -> float:
        return interpolate(miles * METERS_PER_MILE, self.meters, self.seconds)


def build_path(
    points: list[LatLon],
    length_m: float,
    travel_s: float,
    time_marks: list[tuple[int, float]] | None = None,
) -> Path:
    """time_marks: (vertex index, seconds from departure) from the routing API.

    Vertex distances are scaled to the router's length so that mileage matches
    what it reports. Times between marks are interpolated by distance.
    """
    if len(points) < 2:
        raise ValueError("A route needs at least two points")
    cumulative = [0.0]
    for a, b in zip(points, points[1:]):
        cumulative.append(cumulative[-1] + haversine_m(a, b))
    scale = length_m / cumulative[-1] if cumulative[-1] else 1.0
    meters = [m * scale for m in cumulative]

    marks = {i: s for i, s in (time_marks or []) if 0 <= i < len(points)}
    marks[0] = 0.0
    marks[len(points) - 1] = travel_s
    indexes = sorted(marks)
    xs = [meters[i] for i in indexes]
    ys = [marks[i] for i in indexes]
    return Path(points, meters, [interpolate(m, xs, ys) for m in meters])


@dataclass(frozen=True)
class Checkpoint:
    mile: float
    position: LatLon
    seconds: float  # drive time from departure
    covers_miles: float  # stretch of road this sample stands for


def sample_path(path: Path, interval_miles: float) -> list[Checkpoint]:
    """Origin, every interval, and the destination.

    Each checkpoint represents the road halfway to each neighbour, so the
    covered miles always add up to the route length.
    """
    total = path.total_miles
    marks = [0.0]
    mile = float(interval_miles)
    while mile < total - 1:  # skip a sample within a mile of the destination
        marks.append(mile)
        mile += interval_miles
    marks.append(total)

    checkpoints = []
    for i, m in enumerate(marks):
        before = (m - marks[i - 1]) / 2 if i else 0.0
        after = (marks[i + 1] - m) / 2 if i < len(marks) - 1 else 0.0
        checkpoints.append(Checkpoint(m, path.position(m), path.seconds_at(m), before + after))
    return checkpoints


def corridor_grid(
    paths: list[Path], half_width_miles: float = 35, spacing_miles: float = 22, max_points: int = 250
) -> tuple[list[LatLon], float]:
    """Evenly spaced points around the routes, used to draw the heatmap.

    A heatmap adds up overlapping points, so even spacing matters: it keeps
    colour meaning "risk" rather than "many samples here". The grid is
    coarsened until it fits max_points (weather API budget).
    """
    mean_lat = sum(p.points[0][0] + p.points[-1][0] for p in paths) / (2 * len(paths))
    while True:
        dlat = spacing_miles / MILES_PER_DEG_LAT
        dlon = dlat / max(math.cos(math.radians(mean_lat)), 0.2)
        reach = math.ceil(half_width_miles / spacing_miles)
        cells: set[tuple[int, int]] = set()
        for path in paths:
            steps = max(1, math.ceil(path.total_miles / (spacing_miles / 2)))
            for k in range(steps + 1):
                lat, lon = path.position(path.total_miles * k / steps)
                row, col = round(lat / dlat), round(lon / dlon)
                for di in range(-reach, reach + 1):
                    for dj in range(-reach, reach + 1):
                        if math.hypot(di, dj) * spacing_miles <= half_width_miles:
                            cells.add((row + di, col + dj))
        if len(cells) <= max_points:
            return [(round(r * dlat, 4), round(c * dlon, 4)) for r, c in sorted(cells)], spacing_miles
        spacing_miles *= 1.3
        half_width_miles = max(half_width_miles, spacing_miles * 1.2)
