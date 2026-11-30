"""Tests for features added after the mid-checkpoint: map, nearby, bus, profile, frontend, demo seed."""
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from transit.models import Arrival, FeedStatus, Route, ServiceAlert, Station
from transit.mta import parsers
from transit.services import ingest
from transit.tests import samples


def load_static():
    with mock.patch("transit.mta.client.fetch_bytes", return_value=samples.gtfs_static_zip().read()):
        call_command("load_gtfs_static", stdout=mock.MagicMock())


class MapAndNearbyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        load_static()

    def setUp(self):
        cache.clear()

    def test_map_returns_lines_and_stations(self):
        data = self.client.get("/api/map").json()
        lines = {line["route_id"]: line for line in data["lines"]}
        self.assertEqual(lines["A"]["stations"], ["A40", "A32", "A27"])
        a27 = next(s for s in data["stations"] if s["stop_id"] == "A27")
        self.assertIn("A", a27["routes"])
        self.assertEqual(data["stations_with_outages"], [])

    def test_nearby_sorted_by_distance(self):
        times_sq = Station.objects.get(stop_id="R16")
        data = self.client.get(f"/api/stations/nearby?lat={times_sq.lat}&lon={times_sq.lon}&limit=2").json()
        self.assertEqual(data["stations"][0]["stop_id"], "R16")
        self.assertLessEqual(data["stations"][0]["distance_m"], data["stations"][1]["distance_m"])

    def test_nearby_validates_input(self):
        self.assertEqual(self.client.get("/api/stations/nearby?lat=abc&lon=1").status_code, 400)

    def test_arrivals_lists_routes_at_station(self):
        data = self.client.get("/api/arrivals?stop=A27").json()
        self.assertIn("A", [r["route_id"] for r in data["station"]["routes"]])

    def test_arrivals_rejects_bad_limit(self):
        self.assertEqual(self.client.get("/api/arrivals?stop=A27&limit=x").status_code, 400)


class BusTests(TestCase):
    def bus_feed(self, now_ts):
        from google.transit import gtfs_realtime_pb2

        feed = gtfs_realtime_pb2.FeedMessage()
        feed.header.gtfs_realtime_version = "1.0"
        entity = feed.entity.add(id="b1")
        entity.trip_update.trip.trip_id = "MQ_B6-Weekday-1"
        entity.trip_update.trip.route_id = "M15"
        entity.trip_update.trip.direction_id = 1
        for stop_id, offset in [("401921", -400), ("401922", 240), ("401923", 480)]:
            stu = entity.trip_update.stop_time_update.add()
            stu.stop_id = stop_id
            stu.arrival.time = now_ts + offset
        return feed

    def test_parser_keeps_numeric_stop_and_direction(self):
        rows = parsers.parse_bus_trip_updates(self.bus_feed(samples.NOW_TS), now=samples.NOW)
        self.assertEqual([r["station_id"] for r in rows], ["401922", "401923"])
        self.assertEqual(rows[0]["direction"], "1")

    @override_settings(MTA_BUS_TIME_KEY="")
    def test_ingest_skipped_without_key(self):
        ingest.ingest_bus()
        self.assertFalse(FeedStatus.objects.filter(name="bus").exists())

    @override_settings(MTA_BUS_TIME_KEY="test-key")
    def test_ingest_and_endpoint(self):
        feed = self.bus_feed(int(timezone.now().timestamp()))
        with mock.patch("transit.mta.client.fetch_gtfs_rt", return_value=feed) as fetch:
            ingest.ingest_bus()
        self.assertEqual(fetch.call_args.kwargs["params"], {"key": "test-key"})
        data = self.client.get("/api/bus/arrivals?stop=401922").json()
        self.assertEqual(data["routes"][0]["route_id"], "M15")
        self.assertTrue(data["bus_feed_enabled"])
        # Bus rows never show up as subway arrivals
        self.assertEqual(self.client.get("/api/arrivals?stop=401922").json()["northbound"], [])

    def test_bus_requires_stop(self):
        self.assertEqual(self.client.get("/api/bus/arrivals").status_code, 400)


@override_settings(DEBUG=True, FIREBASE_CREDENTIALS_FILE="")
class ProfileTests(TestCase):
    AUTH = {"HTTP_AUTHORIZATION": "Bearer dev:sarah"}

    def test_get_and_update_language(self):
        self.assertEqual(self.client.get("/api/me", **self.AUTH).json()["preferred_language"], "en")
        resp = self.client.patch("/api/me", '{"preferred_language": "es"}', content_type="application/json", **self.AUTH)
        self.assertEqual(resp.json()["preferred_language"], "es")
        bad = self.client.patch("/api/me", '{"preferred_language": "xx"}', content_type="application/json", **self.AUTH)
        self.assertEqual(bad.status_code, 400)

    def test_my_alerts_use_preferred_language(self):
        ingest.save_alerts(parsers.parse_alerts(samples.ALERTS_JSON, now=samples.NOW))
        load_static()
        self.client.post("/api/me/favorites", '{"route": "A"}', content_type="application/json", **self.AUTH)
        self.client.patch("/api/me", '{"preferred_language": "es"}', content_type="application/json", **self.AUTH)
        alerts = self.client.get("/api/me/alerts", **self.AUTH).json()["alerts"]
        self.assertEqual(alerts[0]["header"], "Los trenes A y C tienen retrasos")


class FrontendTests(TestCase):
    def test_index_served(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "NYC Transit Live")
        self.assertContains(resp, "js/app.js")

    @override_settings(DEBUG=True, FIREBASE_CREDENTIALS_FILE="", FIREBASE_WEB_API_KEY="", MTA_BUS_TIME_KEY="")
    def test_config_js_dev(self):
        body = self.client.get("/config.js").content.decode()
        self.assertIn('"devLogin": true', body)
        self.assertIn('"firebase": null', body)

    @override_settings(FIREBASE_WEB_API_KEY="abc", FIREBASE_WEB_PROJECT_ID="proj", FIREBASE_CREDENTIALS_FILE="/x.json")
    def test_config_js_firebase(self):
        body = self.client.get("/config.js").content.decode()
        self.assertIn('"projectId": "proj"', body)
        self.assertIn('"devLogin": false', body)


class SeedDemoTests(TestCase):
    def test_seed_demo_makes_a_working_app(self):
        call_command("seed_demo", stdout=mock.MagicMock())
        self.assertEqual(Route.objects.count(), 7)
        self.assertTrue(ServiceAlert.objects.filter(alert_id="demo:1").exists())
        self.assertTrue(Arrival.objects.filter(arrival_time__gte=timezone.now() + timedelta(minutes=1)).exists())
        cache.clear()
        lines = {l["route_id"]: l["status"] for l in self.client.get("/api/status").json()["lines"]}
        self.assertEqual(lines["A"], "Delays")
        plan = self.client.get("/api/route?from=A40&to=723").json()
        self.assertEqual([leg["route_id"] for leg in plan["options"][0]["legs"]], ["A", "7"])

    def test_seed_demo_is_repeatable(self):
        call_command("seed_demo", stdout=mock.MagicMock())
        call_command("seed_demo", stdout=mock.MagicMock())
        self.assertEqual(ServiceAlert.objects.filter(alert_id__startswith="demo:").count(), 3)
