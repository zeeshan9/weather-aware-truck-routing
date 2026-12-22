"""Weather risk classification for a loaded truck.

Pure functions with no I/O. Every threshold from the spec lives in this file.

Boundary convention: the spec lists integer bands (e.g. "25-34 mph"), but
forecasts are decimals, so each band runs up to the start of the next one
(34.6 mph is Moderate, 35.0 mph is High).
"""

from dataclasses import dataclass
from enum import IntEnum


class Level(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


# Sustained wind, mph: lower bound of each level.
WIND_MODERATE_MPH = 25
WIND_HIGH_MPH = 35
WIND_SEVERE_MPH = 45
WIND_NO_TRAVEL_MPH = 55

# Rain, inches per hour.
RAIN_MODERATE = 0.10
RAIN_HIGH = 0.25
RAIN_SEVERE = 0.50
RAIN_NO_TRAVEL_ABOVE = 1.00  # strictly greater than

# Snow, inches per hour.
SNOW_MODERATE = 0.5
SNOW_HIGH = 1.0
SNOW_SEVERE = 2.0
SNOW_NO_TRAVEL_ABOVE = 3.0  # strictly greater than

# Load rules (both "strictly greater than").
SEVERE_WIND_MAX_LOAD_LBS = 30_000  # heavier + 45-54 mph -> No Travel
HIGH_WIND_MAX_LOAD_LBS = 40_000  # heavier + 35-44 mph -> Severe


@dataclass(frozen=True)
class Conditions:
    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float
    gust_mph: float = 0.0  # shown to the driver, not scored


@dataclass(frozen=True)
class Assessment:
    level: Level
    reasons: tuple[str, ...]


def wind_level(mph: float, load_lbs: float) -> Level:
    """Wind level including the load-weight upgrades."""
    if mph >= WIND_NO_TRAVEL_MPH:
        return Level.NO_TRAVEL
    if mph >= WIND_SEVERE_MPH:
        return Level.NO_TRAVEL if load_lbs > SEVERE_WIND_MAX_LOAD_LBS else Level.SEVERE
    if mph >= WIND_HIGH_MPH:
        return Level.SEVERE if load_lbs > HIGH_WIND_MAX_LOAD_LBS else Level.HIGH
    if mph >= WIND_MODERATE_MPH:
        return Level.MODERATE
    return Level.LOW


def rain_level(inches_per_hour: float) -> Level:
    if inches_per_hour > RAIN_NO_TRAVEL_ABOVE:
        return Level.NO_TRAVEL
    if inches_per_hour >= RAIN_SEVERE:
        return Level.SEVERE
    if inches_per_hour >= RAIN_HIGH:
        return Level.HIGH
    if inches_per_hour >= RAIN_MODERATE:
        return Level.MODERATE
    return Level.LOW


def snow_level(inches_per_hour: float) -> Level:
    if inches_per_hour > SNOW_NO_TRAVEL_ABOVE:
        return Level.NO_TRAVEL
    if inches_per_hour >= SNOW_SEVERE:
        return Level.SEVERE
    if inches_per_hour >= SNOW_HIGH:
        return Level.HIGH
    if inches_per_hour >= SNOW_MODERATE:
        return Level.MODERATE
    return Level.LOW


def assess(conditions: Conditions, load_lbs: float) -> Assessment:
    """Overall risk is the worst of wind, rain and snow."""
    factors = (
        (wind_level(conditions.wind_mph, load_lbs), f"Wind {conditions.wind_mph:.0f} mph"),
        (rain_level(conditions.rain_in_hr), f"Rain {conditions.rain_in_hr:.2f} in/hr"),
        (snow_level(conditions.snow_in_hr), f"Snow {conditions.snow_in_hr:.1f} in/hr"),
    )
    worst = max(level for level, _ in factors)
    reasons = tuple(text for level, text in factors if level == worst and level > Level.LOW)
    return Assessment(worst, reasons)
