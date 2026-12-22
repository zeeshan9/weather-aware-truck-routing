"""Hourly forecast for one location."""

from dataclasses import dataclass

from .risk import Conditions

HOUR = 3600


class ForecastUnavailable(Exception):
    pass


@dataclass(frozen=True)
class HourlyForecast:
    """Arrays are parallel; times are unix seconds, one hour apart.

    Following Open-Meteo: wind is the value *at* a timestamp, while rain and
    snow are totals for the hour *ending* at it.
    """

    times: list[int]
    wind_mph: list[float | None]
    gust_mph: list[float | None]
    rain_in: list[float | None]
    snow_in: list[float | None]

    def at(self, unix_time: float) -> Conditions:
        start = self.times[0]
        wind_i = int((unix_time - start + HOUR / 2) // HOUR)  # nearest hour
        precip_i = int((unix_time - start) // HOUR) + 1  # the hour containing the time
        if wind_i < 0 or precip_i >= len(self.times):
            raise ForecastUnavailable("No forecast for that time")
        values = (self.wind_mph[wind_i], self.rain_in[precip_i], self.snow_in[precip_i])
        if any(v is None for v in values):
            raise ForecastUnavailable("The forecast has no data for that time")
        return Conditions(*values, gust_mph=self.gust_mph[wind_i] or 0.0)
