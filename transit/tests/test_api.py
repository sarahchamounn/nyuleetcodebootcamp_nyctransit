import json
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from transit.models import Arrival, EquipmentOutage, FeedStatus, Route, RouteStop, ServiceAlert, Station, Transfer
from transit.mta import parsers
from transit.services import ingest
from transit.tests import samples


class StaticLoadTests(TestCase):
    def test_load_gtfs_static(self):
        with mock.patch("transit.mta.client.fetch_bytes", return_value=samples.gtfs_static_zip().read()):
            call_command("load_gtfs_static", stdout=mock.MagicMock())
        self.assertEqual(Route.objects.count(), 2)
        self.assertEqual(Station.objects.count(), 5)
        order = list(
            RouteStop.objects.filter(route_id="A", direction="N").order_by("sequence").values_list("station_id", flat=True)
        )
        self.assertEqual(order, ["A40", "A32", "A27"])
        self.assertEqual(Transfer.objects.count(), 2)  # self-transfer A27->A27 skipped


class ApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        with mock.patch("transit.mta.client.fetch_bytes", return_value=samples.gtfs_static_zip().read()):
            call_command("load_gtfs_static", stdout=mock.MagicMock())

    def setUp(self):
        cache.clear()
        now = timezone.now()
        Arrival.objects.bulk_create(
            [
                Arrival(feed="ace", route_id="A", trip_id="t1", station_id="A27", direction="N",
                        arrival_time=now + timedelta(minutes=4), fetched_at=now),
                Arrival(feed="ace", route_id="A", trip_id="t2", station_id="A27", direction="S",
                        arrival_time=now + timedelta(minutes=7), fetched_at=now),
                Arrival(feed="ace", route_id="A", trip_id="t0", station_id="A27", direction="N",
                        arrival_time=now - timedelta(minutes=3), fetched_at=now),
                Arrival(feed="ace", route_id="A", trip_id="t3", station_id="A40", direction="N",
                        arrival_time=now + timedelta(minutes=2), fetched_at=now),
            ]
        )
        ingest.save_alerts(parsers.parse_alerts(samples.ALERTS_JSON, now=samples.NOW))
        ingest.save_equipment(parsers.parse_equipment_list(samples.EQUIPMENT_JSON))
        ingest.save_outages(parsers.parse_outages(samples.OUTAGES_JSON))

    def test_arrivals(self):
        data = self.client.get("/api/arrivals?stop=A27").json()
        self.assertEqual(data["station"]["name"], "42 St-Port Authority")
        self.assertEqual([a["trip_id"] for a in data["northbound"]], ["t1"])  # past train hidden
        self.assertEqual(len(data["southbound"]), 1)
        self.assertEqual(data["elevator_outages"], 1)

    def test_arrivals_requires_stop(self):
        self.assertEqual(self.client.get("/api/arrivals").status_code, 400)

    def test_status_dashboard(self):
        lines = {l["route_id"]: l for l in self.client.get("/api/status").json()["lines"]}
        self.assertEqual(lines["A"]["status"], "Delays")
        self.assertEqual(lines["N"]["status"], "Good service")

    def test_alerts_filter_and_language(self):
        data = self.client.get("/api/alerts?route=A&lang=es").json()
        self.assertEqual(len(data["alerts"]), 1)
        self.assertEqual(data["alerts"][0]["header"], "Los trenes A y C tienen retrasos")

    def test_accessibility_links_outage_to_station(self):
        outages = self.client.get("/api/accessibility?stop=A27").json()["outages"]
        self.assertEqual(outages[0]["equipment"], "EL101")
        self.assertEqual(EquipmentOutage.objects.get().station_id, "A27")

    def test_route_planner_direct_and_transfer(self):
        data = self.client.get("/api/route?from=A40&to=A27").json()
        self.assertEqual(data["options"][0]["legs"][0]["route_id"], "A")
        self.assertIsNotNone(data["options"][0]["next_departure"])

        data = self.client.get("/api/route?from=A40&to=R14").json()
        legs = data["options"][0]["legs"]
        self.assertEqual([l["route_id"] for l in legs], ["A", "N"])
        self.assertEqual((legs[0]["to_station"], legs[1]["from_station"]), ("A27", "R16"))

    def test_route_planner_unknown_station(self):
        self.assertEqual(self.client.get("/api/route?from=A40&to=ZZZ").status_code, 404)

    def test_stations_search(self):
        names = [s["name"] for s in self.client.get("/api/stations?q=42").json()["stations"]]
        self.assertIn("Times Sq-42 St", names)


@override_settings(DEBUG=True, FIREBASE_CREDENTIALS_FILE="")
class FavoritesTests(TestCase):
    AUTH = {"HTTP_AUTHORIZATION": "Bearer dev:sarah"}

    @classmethod
    def setUpTestData(cls):
        with mock.patch("transit.mta.client.fetch_bytes", return_value=samples.gtfs_static_zip().read()):
            call_command("load_gtfs_static", stdout=mock.MagicMock())

    def post(self, body):
        return self.client.post("/api/me/favorites", json.dumps(body), content_type="application/json", **self.AUTH)

    def test_requires_login(self):
        self.assertEqual(self.client.get("/api/me/favorites").status_code, 401)

    def test_add_list_delete(self):
        created = self.post({"station": "A27"})
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.post({"station": "A27"}).status_code, 409)
        self.assertEqual(self.post({"route": "N"}).status_code, 201)
        self.assertEqual(self.post({"station": "A27", "route": "N"}).status_code, 400)

        favs = self.client.get("/api/me/favorites", **self.AUTH).json()["favorites"]
        self.assertEqual(len(favs), 2)
        response = self.client.delete(f"/api/me/favorites/{created.json()['id']}", **self.AUTH)
        self.assertEqual(response.status_code, 204)

    def test_my_alerts_matches_favorite_station_routes(self):
        ingest.save_alerts(parsers.parse_alerts(samples.ALERTS_JSON, now=samples.NOW))
        self.post({"station": "A27"})  # A train stops here, and the A has a delay alert
        alerts = self.client.get("/api/me/alerts", **self.AUTH).json()["alerts"]
        self.assertEqual([a["type"] for a in alerts], ["Delays"])


class PollerTests(TestCase):
    def test_failed_feed_is_recorded_not_raised(self):
        from transit.mta.client import FeedError

        with mock.patch("transit.mta.client.fetch_json", side_effect=FeedError("timeout")):
            ingest.ingest_alerts()
        status = FeedStatus.objects.get(name="alerts")
        self.assertFalse(status.ok)
        self.assertIn("timeout", status.error)

    def test_subway_snapshot_replaces_previous(self):
        feed = samples.trip_update_feed(int(timezone.now().timestamp()))
        with mock.patch("transit.mta.client.fetch_gtfs_rt", return_value=feed):
            ingest.ingest_subway_feed("ace", "http://example")
            ingest.ingest_subway_feed("ace", "http://example")
        self.assertEqual(Arrival.objects.filter(feed="ace").count(), 2)
        self.assertTrue(FeedStatus.objects.get(name="subway:ace").ok)
