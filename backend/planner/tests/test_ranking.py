from django.test import SimpleTestCase

from planner.domain.ranking import explain, rank, summarize
from planner.domain.risk import Level as L


def route(route_id, segments, seconds=3600):
    return summarize(route_id, segments, seconds)


def winner(*routes):
    return rank(list(routes))[0].route_id


class RankingTests(SimpleTestCase):
    def test_fewest_severe_miles_beats_everything_after_it(self):
        fast_but_severe = route("a", [(10, L.SEVERE), (90, L.LOW)], 1000)
        slow_and_high = route("b", [(100, L.HIGH)], 9000)
        self.assertEqual(winner(fast_but_severe, slow_and_high), "b")

    def test_then_fewest_high_miles(self):
        a = route("a", [(20, L.HIGH), (80, L.LOW)])
        b = route("b", [(10, L.HIGH), (90, L.MODERATE)])
        self.assertEqual(winner(a, b), "b")

    def test_then_lowest_average_risk(self):
        a = route("a", [(50, L.MODERATE), (50, L.LOW)], 1000)
        b = route("b", [(100, L.LOW)], 2000)
        self.assertEqual(winner(a, b), "b")

    def test_then_shortest_travel_time(self):
        a = route("a", [(100, L.LOW)], 2000)
        b = route("b", [(120, L.LOW)], 1000)
        self.assertEqual(winner(a, b), "b")
        self.assertIn("faster", explain(rank([a, b])))

    def test_no_travel_is_never_preferred_over_severe(self):
        blocked = route("a", [(5, L.NO_TRAVEL), (95, L.LOW)])
        severe = route("b", [(100, L.SEVERE)])
        self.assertEqual(winner(blocked, severe), "b")

    def test_average_is_weighted_by_distance(self):
        stats = route("a", [(75, L.LOW), (25, L.NO_TRAVEL)])
        self.assertEqual(stats.average_risk, 1.0)
        self.assertEqual(stats.worst_level, L.NO_TRAVEL)
