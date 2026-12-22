"""The whole request path with both third-party APIs faked."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from planner.clients.tomtom import decode_polyline, geocode



class FakeResponse:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body


def encode_polyline(points):
    out, previous = [], (0, 0)
    for point in points:
        current = tuple(round(v * 1e5) for v in point)
        for delta in (current[0] - previous[0], current[1] - previous[1]):
            value = ~(delta << 1) if delta < 0 else delta << 1
            while value >= 0x20:
                out.append(chr((0x20 | (value & 0x1F)) + 63))
                value >>= 5
            out.append(chr(value + 63))
        previous = current
    return "".join(out)


def tomtom_route(lat, miles, hours):
    points = [(lat, -100 + i * 0.1) for i in range(41)]
    return {
        "summary": {"lengthInMeters": miles * 1609.344, "travelTimeInSeconds": hours * 3600},
        "legs": [{"encodedPolyline": encode_polyline(points), "encodedPolylinePrecision": 5}],
        "progress": [{"pointIndex": 20, "travelTimeInSeconds": hours * 1800}],
    }


class PolylineTests(SimpleTestCase):
    def test_decodes_the_published_example(self):
        self.assertEqual(
            decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@", 5),
            [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)],
        )


@override_settings(TOMTOM_API_KEY="test-key")
class GeocodeTests(SimpleTestCase):
    def test_city_and_state_is_not_mistaken_for_a_street(self):
        street = {"address": {"freeformAddress": "Cheyenne Way", "countrySubdivision": "ON"}, "position": {"lat": 45, "lon": -75}}
        city = {"address": {"freeformAddress": "Cheyenne, WY", "countrySubdivision": "WY"}, "position": {"lat": 41, "lon": -105}}

        def search(url, params, timeout):
            return FakeResponse({"results": [city] if "entityTypeSet" in params else [street]})

        cache.clear()
        with patch("requests.get", side_effect=search):
            self.assertEqual(geocode("Cheyenne, WY").label, "Cheyenne, WY")


def fake_get(url, params, timeout):
    if "/geocode/" in url:
        return FakeResponse({"results": [{"address": {"freeformAddress": "A town"}, "position": {"lat": 35, "lon": -100}}]})
    if "calculateRoute" in url:
        return FakeResponse({"routes": [tomtom_route(35, 225, 4), tomtom_route(37, 250, 5), tomtom_route(33, 260, 5)]})

    # Open-Meteo: a gale over the shortest route (lat 35), calm elsewhere.
    start = datetime.fromisoformat(params["start_hour"]).replace(tzinfo=timezone.utc)
    end = datetime.fromisoformat(params["end_hour"]).replace(tzinfo=timezone.utc)
    times = list(range(int(start.timestamp()), int(end.timestamp()) + 1, 3600))
    results = []
    for lat in map(float, params["latitude"].split(",")):
        wind = 50 if 34.8 < lat < 35.2 else 10
        hourly = {name: [0.0] * len(times) for name in ("rain", "showers", "snowfall", "wind_gusts_10m")}
        results.append({"hourly": {**hourly, "time": times, "wind_speed_10m": [wind] * len(times)}})
    return FakeResponse(results)


@override_settings(TOMTOM_API_KEY="test-key")
class PlanApiTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def post(self, **overrides):
        body = {
            "origin": "Amarillo, TX",
            "destination": "Elsewhere",
            "departAt": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
            "loadLbs": 42_000,
            "intervalMiles": 25,
        }
        return self.client.post("/api/plan", {**body, **overrides}, content_type="application/json")

    @patch("requests.get", side_effect=fake_get)
    def test_recommends_the_route_that_avoids_the_wind(self, get):
        response = self.post()
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(len(data["routes"]), 3)
        self.assertEqual(data["recommendation"]["routeId"], "route-2")
        self.assertFalse(data["recommendation"]["doNotTravel"])
        self.assertEqual(data["routes"][-1]["id"], "route-1")
        self.assertEqual(data["routes"][-1]["worstLevel"], 4)  # 50 mph and > 30k lb
        self.assertEqual(len(data["routes"][0]["checkpoints"]), 11)
        self.assertEqual(len(data["heatmap"]["points"][0]["levels"]), 49)

    @patch("requests.get", side_effect=fake_get)
    def test_weather_is_fetched_in_one_call_and_then_cached(self, get):
        departure = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
        self.post(departAt=departure)
        weather_calls = lambda: sum("open-meteo" in c.args[0] for c in get.call_args_list)
        first = weather_calls()
        self.post(departAt=departure)
        self.assertLessEqual(first, 2)  # batches of 100 locations
        self.assertEqual(weather_calls(), first)

    def test_rejects_bad_input(self):
        self.assertEqual(self.post(loadLbs=-1).status_code, 400)
        self.assertEqual(self.post(intervalMiles=7).status_code, 400)
        self.assertEqual(self.post(departAt="2001-01-01T00:00:00Z").status_code, 400)

    def test_upstream_errors_never_expose_the_api_key(self):
        import requests

        boom = requests.ConnectionError("https://api.tomtom.com/?key=test-key")
        with patch("requests.get", side_effect=boom), self.assertLogs("planner.views", "WARNING") as logs:
            response = self.post()
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("test-key", response.content.decode() + "".join(logs.output))
