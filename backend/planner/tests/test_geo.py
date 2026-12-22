from django.test import SimpleTestCase

from planner.domain.forecast import HOUR, ForecastUnavailable, HourlyForecast
from planner.domain.geo import METERS_PER_MILE, build_path, corridor_grid, sample_path


def straight_path(miles=100, hours=2, marks=None):
    return build_path([(35.0, -100.0), (35.0, -99.0), (35.0, -98.0)], miles * METERS_PER_MILE, hours * HOUR, marks)


class SamplingTests(SimpleTestCase):
    def test_every_interval_plus_both_ends(self):
        checkpoints = sample_path(straight_path(110), 25)
        self.assertEqual([round(c.mile) for c in checkpoints], [0, 25, 50, 75, 100, 110])

    def test_covered_miles_add_up_to_route_length(self):
        checkpoints = sample_path(straight_path(110), 25)
        self.assertAlmostEqual(sum(c.covers_miles for c in checkpoints), 110)

    def test_no_duplicate_sample_next_to_destination(self):
        checkpoints = sample_path(straight_path(100.4), 25)
        self.assertEqual(len(checkpoints), 5)

    def test_eta_follows_router_timing_not_average_speed(self):
        # First half of the road takes 90 of the 120 minutes (e.g. traffic).
        path = straight_path(100, 2, marks=[(1, 5400)])
        self.assertAlmostEqual(path.seconds_at(50), 5400, delta=1)
        self.assertAlmostEqual(path.seconds_at(75), 6300, delta=1)

    def test_corridor_grid_respects_point_budget(self):
        long_route = build_path([(35.0, -118.0), (35.0, -82.0)], 2000 * METERS_PER_MILE, 30 * HOUR)
        points, spacing = corridor_grid([long_route], max_points=100)
        self.assertLessEqual(len(points), 100)
        self.assertGreater(spacing, 22)


class ForecastTests(SimpleTestCase):
    forecast = HourlyForecast(
        times=[0, HOUR, 2 * HOUR],
        wind_mph=[10, 20, 30],
        gust_mph=[15, 25, 35],
        rain_in=[0.0, 0.3, 0.7],
        snow_in=[0, 0, 0],
    )

    def test_wind_uses_nearest_hour_and_rain_the_hour_containing_the_eta(self):
        early = self.forecast.at(0.25 * HOUR)
        late = self.forecast.at(0.75 * HOUR)
        self.assertEqual((early.wind_mph, early.rain_in_hr), (10, 0.3))
        self.assertEqual((late.wind_mph, late.rain_in_hr), (20, 0.3))

    def test_time_beyond_forecast_raises(self):
        with self.assertRaises(ForecastUnavailable):
            self.forecast.at(2 * HOUR)
