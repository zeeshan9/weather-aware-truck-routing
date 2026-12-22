"""Open-Meteo hourly forecasts, fetched in batches and cached per location."""

from datetime import datetime, timezone

import requests
from django.core.cache import cache

from ..domain.forecast import HourlyForecast
from .errors import UpstreamError

URL = "https://api.open-meteo.com/v1/forecast"
BATCH_SIZE = 100  # keeps the request URL a sensible length
CACHE_SECONDS = 1800
# Forecast grids are a few miles wide, so nearby samples can share one lookup.
GRID_DEGREES = 0.1

Location = tuple[float, float]


def snap(location: Location) -> Location:
    return tuple(round(round(v / GRID_DEGREES) * GRID_DEGREES, 2) for v in location)


def _hour(unix_time: int) -> str:
    return datetime.fromtimestamp(unix_time, timezone.utc).strftime("%Y-%m-%dT%H:00")


def _fetch_batch(locations: list[Location], start: int, end: int) -> list[HourlyForecast]:
    params = {
        "latitude": ",".join(str(lat) for lat, _ in locations),
        "longitude": ",".join(str(lon) for _, lon in locations),
        "hourly": "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",  # also switches snowfall from cm to inches
        "timeformat": "unixtime",
        "start_hour": _hour(start),
        "end_hour": _hour(end),
    }
    try:
        response = requests.get(URL, params=params, timeout=25)
    except requests.RequestException:
        raise UpstreamError("Could not reach the weather service. Please try again.") from None
    if response.status_code == 429:
        raise UpstreamError("The free weather service is rate limiting requests. Wait a minute and retry.")
    if response.status_code != 200:
        raise UpstreamError(f"The weather service returned an error ({response.status_code}).")
    data = response.json()
    results = data if isinstance(data, list) else [data]  # one location -> bare object
    if len(results) != len(locations):
        raise UpstreamError("The weather service returned an incomplete response.")

    forecasts = []
    for result in results:
        hourly = result["hourly"]
        rain = [None if r is None or s is None else r + s for r, s in zip(hourly["rain"], hourly["showers"])]
        forecasts.append(
            HourlyForecast(
                times=hourly["time"],
                wind_mph=hourly["wind_speed_10m"],
                gust_mph=hourly["wind_gusts_10m"],
                rain_in=rain,
                snow_in=hourly["snowfall"],
            )
        )
    return forecasts


def forecasts_for(locations: list[Location], start: int, end: int) -> dict[Location, HourlyForecast]:
    """Forecasts keyed by snapped location. Only uncached locations are requested."""
    unique = list(dict.fromkeys(map(snap, locations)))
    keys = {loc: f"wx:{loc[0]}:{loc[1]}:{_hour(start)}:{_hour(end)}" for loc in unique}
    cached = cache.get_many(keys.values())
    result = {loc: cached[key] for loc, key in keys.items() if key in cached}
    missing = [loc for loc in unique if loc not in result]
    for i in range(0, len(missing), BATCH_SIZE):
        batch = missing[i : i + BATCH_SIZE]
        for loc, forecast in zip(batch, _fetch_batch(batch, start, end)):
            result[loc] = forecast
            cache.set(keys[loc], forecast, CACHE_SECONDS)
    return result
