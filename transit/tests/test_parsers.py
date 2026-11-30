from django.test import SimpleTestCase

from transit.mta import parsers
from transit.tests import samples


class TripUpdateParserTests(SimpleTestCase):
    def test_keeps_future_arrivals_and_splits_direction(self):
        rows = parsers.parse_trip_updates(samples.trip_update_feed(), now=samples.NOW)
        self.assertEqual([r["station_id"] for r in rows], ["A32", "A27"])  # past stop dropped
        self.assertTrue(all(r["direction"] == "N" and r["route_id"] == "A" for r in rows))

    def test_split_stop_id(self):
        self.assertEqual(parsers.split_stop_id("A27N"), ("A27", "N"))
        self.assertEqual(parsers.split_stop_id("A27"), ("A27", ""))


class AlertParserTests(SimpleTestCase):
    def setUp(self):
        self.rows = {r["alert_id"]: r for r in parsers.parse_alerts(samples.ALERTS_JSON, now=samples.NOW)}

    def test_active_delay(self):
        alert = self.rows["lmm:alert:1"]
        self.assertTrue(alert["is_active"])
        self.assertEqual(alert["mode"], "subway")
        self.assertEqual(alert["alert_type"], "Delays")
        self.assertEqual(alert["route_ids"], ["A", "C"])
        self.assertEqual(alert["header"], "A and C trains are delayed")  # plain text beats html
        self.assertIn("es", alert["translations"])

    def test_future_planned_work_is_not_active(self):
        alert = self.rows["lmm:planned:2"]
        self.assertFalse(alert["is_active"])
        self.assertEqual(alert["stop_ids"], ["L08"])


class ElevatorParserTests(SimpleTestCase):
    def test_equipment(self):
        (row,) = parsers.parse_equipment_list(samples.EQUIPMENT_JSON)
        self.assertEqual(row["gtfs_stop_ids"], ["A27"])
        self.assertTrue(row["ada"])

    def test_outage_dates_are_new_york_time(self):
        (row,) = parsers.parse_outages(samples.OUTAGES_JSON)
        self.assertEqual(row["outage_start"].hour, 8)
        self.assertEqual(str(row["outage_start"].tzinfo), "America/New_York")
        self.assertFalse(row["is_upcoming"])
