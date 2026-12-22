from django.test import SimpleTestCase

from planner.domain.risk import Conditions, Level, assess, rain_level, snow_level, wind_level

LIGHT = 10_000


class WindTests(SimpleTestCase):
    def test_band_edges(self):
        cases = [(0, 0), (24.9, 0), (25, 1), (34.9, 1), (35, 2), (44.9, 2), (45, 3), (54.9, 3), (55, 4)]
        for mph, expected in cases:
            with self.subTest(mph=mph):
                self.assertEqual(wind_level(mph, LIGHT), Level(expected))

    def test_55_mph_is_no_travel_for_any_load(self):
        for load in (0, 30_000, 48_000):
            self.assertEqual(wind_level(55, load), Level.NO_TRAVEL)

    def test_severe_wind_over_30k_is_no_travel(self):
        self.assertEqual(wind_level(45, 30_000), Level.SEVERE)
        self.assertEqual(wind_level(45, 30_001), Level.NO_TRAVEL)

    def test_high_wind_over_40k_is_severe(self):
        self.assertEqual(wind_level(35, 40_000), Level.HIGH)
        self.assertEqual(wind_level(35, 40_001), Level.SEVERE)

    def test_load_does_not_change_lighter_wind(self):
        self.assertEqual(wind_level(34, 48_000), Level.MODERATE)


class PrecipitationTests(SimpleTestCase):
    def test_rain_edges(self):
        cases = [(0.099, 0), (0.10, 1), (0.25, 2), (0.50, 3), (1.00, 3), (1.001, 4)]
        for value, expected in cases:
            with self.subTest(rain=value):
                self.assertEqual(rain_level(value), Level(expected))

    def test_snow_edges(self):
        cases = [(0.49, 0), (0.5, 1), (1.0, 2), (2.0, 3), (3.0, 3), (3.01, 4)]
        for value, expected in cases:
            with self.subTest(snow=value):
                self.assertEqual(snow_level(value), Level(expected))


class AssessTests(SimpleTestCase):
    def test_worst_factor_wins_and_is_named(self):
        result = assess(Conditions(wind_mph=26, rain_in_hr=0.6, snow_in_hr=0), LIGHT)
        self.assertEqual(result.level, Level.SEVERE)
        self.assertEqual(result.reasons, ("Rain 0.60 in/hr",))

    def test_calm_weather_has_no_reasons(self):
        result = assess(Conditions(5, 0, 0), LIGHT)
        self.assertEqual((result.level, result.reasons), (Level.LOW, ()))
