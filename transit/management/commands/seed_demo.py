"""Load a small demo dataset so the app works with no internet (backup for the live demo).

    python manage.py seed_demo           # load demo stations, lines, alerts, outages, arrivals
    python manage.py seed_demo --loop    # keep regenerating arrivals every 30 s (acts like the poller)

Seven lines with their main stations, real GTFS stop IDs and approximate coordinates.
It is NOT the full network: use `load_gtfs_static` + `poll_feeds` for real data.
Refuses to run over a full static GTFS load unless you pass --force.
"""
import random
import time
from datetime import timedelta

from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from transit.models import (
    Arrival,
    Equipment,
    EquipmentOutage,
    FeedStatus,
    Route,
    RouteStop,
    ServiceAlert,
    Station,
    Transfer,
)

# route_id: (color, long name, [(stop_id, name, lat, lon), ...] in northbound / uptown order)
LINES = {
    "1": ("EE352E", "Broadway - 7 Avenue Local", [
        ("142", "South Ferry", 40.7020, -74.0130),
        ("137", "Chambers St", 40.7155, -74.0093),
        ("132", "14 St", 40.7378, -74.0002),
        ("127", "Times Sq-42 St", 40.7553, -73.9871),
        ("125", "59 St-Columbus Circle", 40.7682, -73.9819),
        ("123", "72 St", 40.7785, -73.9819),
        ("120", "96 St", 40.7939, -73.9724),
        ("116", "116 St-Columbia University", 40.8078, -73.9641),
    ]),
    "4": ("00933C", "Lexington Avenue Express", [
        ("420", "Bowling Green", 40.7049, -74.0141),
        ("418", "Fulton St", 40.7101, -74.0094),
        ("640", "Brooklyn Bridge-City Hall", 40.7131, -74.0042),
        ("635", "14 St-Union Sq", 40.7347, -73.9907),
        ("631", "Grand Central-42 St", 40.7519, -73.9768),
        ("629", "59 St", 40.7626, -73.9676),
        ("626", "86 St", 40.7795, -73.9555),
        ("621", "125 St", 40.8042, -73.9375),
    ]),
    "6": ("00933C", "Lexington Avenue Local", [
        ("640", "Brooklyn Bridge-City Hall", 40.7131, -74.0042),
        ("639", "Canal St", 40.7188, -74.0002),
        ("636", "Astor Pl", 40.7300, -73.9911),
        ("635", "14 St-Union Sq", 40.7347, -73.9907),
        ("634", "23 St", 40.7398, -73.9866),
        ("631", "Grand Central-42 St", 40.7519, -73.9768),
        ("629", "59 St", 40.7626, -73.9676),
        ("626", "86 St", 40.7795, -73.9555),
    ]),
    "A": ("0039A6", "8 Avenue Express", [
        ("A41", "Jay St-MetroTech", 40.6923, -73.9873),
        ("A40", "High St", 40.6993, -73.9905),
        ("A36", "Chambers St", 40.7143, -74.0086),
        ("A32", "W 4 St-Wash Sq", 40.7323, -74.0005),
        ("A31", "14 St", 40.7404, -74.0020),
        ("A28", "34 St-Penn Station", 40.7522, -73.9934),
        ("A27", "42 St-Port Authority Bus Terminal", 40.7573, -73.9898),
        ("A24", "59 St-Columbus Circle", 40.7681, -73.9819),
        ("A15", "125 St", 40.8111, -73.9524),
        ("A09", "168 St", 40.8407, -73.9394),
    ]),
    "N": ("FCCC0A", "Broadway Express", [
        ("R20", "14 St-Union Sq", 40.7359, -73.9906),
        ("R17", "34 St-Herald Sq", 40.7497, -73.9877),
        ("R16", "Times Sq-42 St", 40.7548, -73.9867),
        ("R14", "57 St-7 Av", 40.7646, -73.9807),
        ("R11", "Lexington Av/59 St", 40.7627, -73.9673),
        ("R09", "Queensboro Plaza", 40.7508, -73.9401),
        ("R01", "Astoria-Ditmars Blvd", 40.7752, -73.9120),
    ]),
    "7": ("B933AD", "Flushing Local", [
        ("726", "34 St-Hudson Yards", 40.7559, -74.0022),
        ("725", "Times Sq-42 St", 40.7555, -73.9874),
        ("724", "5 Av", 40.7538, -73.9818),
        ("723", "Grand Central-42 St", 40.7515, -73.9761),
        ("721", "Vernon Blvd-Jackson Av", 40.7426, -73.9536),
        ("719", "Court Sq", 40.7471, -73.9455),
        ("718", "Queensboro Plaza", 40.7509, -73.9402),
        ("712", "61 St-Woodside", 40.7457, -73.9028),
        ("707", "Junction Blvd", 40.7493, -73.8695),
        ("701", "Flushing-Main St", 40.7596, -73.8301),
    ]),
    "L": ("A7A9AC", "14 St-Canarsie Local", [
        ("L29", "Canarsie-Rockaway Pkwy", 40.6466, -73.9018),
        ("L17", "Myrtle-Wyckoff Avs", 40.6995, -73.9119),
        ("L10", "Lorimer St", 40.7140, -73.9503),
        ("L08", "Bedford Av", 40.7172, -73.9567),
        ("L06", "1 Av", 40.7307, -73.9816),
        ("L03", "14 St-Union Sq", 40.7348, -73.9899),
        ("L02", "6 Av", 40.7377, -73.9970),
        ("L01", "8 Av", 40.7398, -74.0025),
    ]),
}

# Walking transfers inside station complexes (both directions are added).
TRANSFERS = [
    ("127", "R16"), ("127", "725"), ("R16", "725"), ("A27", "127"), ("A27", "R16"), ("A27", "725"),
    ("635", "R20"), ("635", "L03"), ("R20", "L03"),
    ("125", "A24"), ("631", "723"), ("R09", "718"), ("A31", "L01"), ("132", "L02"), ("629", "R11"),
]

ALERTS = [
    {
        "alert_id": "demo:1",
        "alert_type": "Delays",
        "route_ids": ["A", "C"],
        "header": "A trains are running with delays while we address a signal problem at 59 St-Columbus Circle.",
        "translations": {
            "en": "A trains are running with delays while we address a signal problem at 59 St-Columbus Circle.",
            "es": "Los trenes A circulan con retrasos mientras solucionamos un problema de señales en 59 St-Columbus Circle.",
            "zh": "由于59 St-Columbus Circle站信号故障，A线列车运行延误。",
        },
    },
    {
        "alert_id": "demo:2",
        "alert_type": "Planned - Part Suspended",
        "route_ids": ["L"],
        "header": "No L trains between 8 Av and Myrtle-Wyckoff Avs this weekend. Take free shuttle buses.",
        "translations": {
            "en": "No L trains between 8 Av and Myrtle-Wyckoff Avs this weekend. Take free shuttle buses.",
            "es": "No hay trenes L entre 8 Av y Myrtle-Wyckoff Avs este fin de semana. Tome los autobuses gratuitos.",
            "zh": "本周末8 Av至Myrtle-Wyckoff Avs之间无L线列车，请乘坐免费接驳巴士。",
        },
    },
    {
        "alert_id": "demo:3",
        "alert_type": "Reroute",
        "route_ids": ["7"],
        "header": "Some Flushing-bound 7 trains run express from Queensboro Plaza to 61 St-Woodside.",
        "translations": {
            "en": "Some Flushing-bound 7 trains run express from Queensboro Plaza to 61 St-Woodside.",
            "es": "Algunos trenes 7 hacia Flushing van expresos de Queensboro Plaza a 61 St-Woodside.",
            "zh": "部分开往Flushing的7线列车在Queensboro Plaza至61 St-Woodside之间运行快车。",
        },
    },
]

# (equipment, type, station stop_id, station name, serving, ADA, reason, upcoming, hours until return)
OUTAGES = [
    ("EL236", "EL", "127", "Times Sq-42 St", "Street to mezzanine for 1/2/3 service", True, "Repair", False, 30),
    ("ES621", "ES", "635", "14 St-Union Sq", "Mezzanine to L platform", False, "Capital replacement", False, 24 * 20),
    ("EL411", "EL", "A28", "34 St-Penn Station", "Mezzanine to uptown A/C/E platform", True, "Preventive maintenance", True, 48),
]


class Command(BaseCommand):
    help = "Load an offline demo dataset (stations, lines, alerts, outages, live-looking arrivals)."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="Keep regenerating arrivals every 30 s")
        parser.add_argument("--force", action="store_true", help="Run even if a full static GTFS is loaded")

    def handle(self, *args, **opts):
        if Station.objects.count() > 100 and not opts["force"]:
            raise CommandError("A full static GTFS seems to be loaded; seed_demo would overwrite parts of it. Use --force.")
        self.load_static()
        self.load_live()
        cache.clear()
        self.stdout.write(self.style.SUCCESS(
            f"Demo data loaded: {len(LINES)} lines, {Station.objects.count()} stations, "
            f"{Arrival.objects.count()} arrivals, {len(ALERTS)} alerts, {len(OUTAGES)} outages."
        ))
        while opts["loop"]:
            time.sleep(30)
            self.load_arrivals()
            self.stdout.write(f"[{timezone.localtime():%H:%M:%S}] demo arrivals refreshed")

    @transaction.atomic
    def load_static(self):
        for order, (route_id, (color, long_name, stops)) in enumerate(LINES.items()):
            Route.objects.update_or_create(
                route_id=route_id,
                defaults={"short_name": route_id, "long_name": long_name, "color": color,
                          "text_color": "000000" if color == "FCCC0A" else "FFFFFF", "sort_order": order},
            )
            for stop_id, name, lat, lon in stops:
                Station.objects.update_or_create(stop_id=stop_id, defaults={"name": name, "lat": lat, "lon": lon})
            RouteStop.objects.filter(route_id=route_id).delete()
            for direction, ordered in (("N", stops), ("S", list(reversed(stops)))):
                RouteStop.objects.bulk_create(
                    [RouteStop(route_id=route_id, station_id=s[0], direction=direction, sequence=i)
                     for i, s in enumerate(ordered)]
                )
        for a, b in TRANSFERS:
            for x, y in ((a, b), (b, a)):
                Transfer.objects.get_or_create(from_station_id=x, to_station_id=y, defaults={"min_transfer_seconds": 180})

    def load_live(self):
        now = timezone.now()
        with transaction.atomic():
            ServiceAlert.objects.filter(alert_id__startswith="demo:").delete()
            for alert in ALERTS:
                ServiceAlert.objects.create(
                    mode="subway", description="", stop_ids=[], is_active=True,
                    active_start=now - timedelta(minutes=25), active_end=now + timedelta(hours=6), **alert,
                )
            EquipmentOutage.objects.all().delete()
            for code, kind, stop_id, name, serving, ada, reason, upcoming, hours in OUTAGES:
                eq, _ = Equipment.objects.update_or_create(
                    equipment_id=code,
                    defaults={"equipment_type": kind, "station_name": name, "serving": serving, "ada": ada,
                              "gtfs_stop_ids": [stop_id], "station_id": stop_id},
                )
                EquipmentOutage.objects.create(
                    equipment_code=code, equipment=eq, station_id=stop_id, equipment_type=kind, station_name=name,
                    serving=serving, ada=ada, reason=reason, is_upcoming=upcoming,
                    outage_start=now + timedelta(hours=12) if upcoming else now - timedelta(hours=5),
                    estimated_return=now + timedelta(hours=hours),
                )
        self.load_arrivals()

    def load_arrivals(self):
        """Trains every few minutes in both directions, ~2 min between stations (slower on delayed lines)."""
        now = timezone.now()
        rng = random.Random(42)
        rows = []
        for route_id, (_, _, stops) in LINES.items():
            headway = {"A": 9, "L": 12, "7": 5}.get(route_id, 6)
            per_stop = 3 if route_id == "A" else 2
            for direction, ordered in (("N", stops), ("S", list(reversed(stops)))):
                offset = rng.randint(0, headway - 1)
                for trip_no in range(-len(ordered), 10):
                    start = now + timedelta(minutes=offset + trip_no * headway)
                    trip_id = f"demo_{route_id}{direction}_{trip_no}"
                    for i, (stop_id, *_rest) in enumerate(ordered):
                        when = start + timedelta(minutes=i * per_stop, seconds=rng.randint(0, 50))
                        if now - timedelta(minutes=1) <= when <= now + timedelta(minutes=45):
                            rows.append(Arrival(feed=f"demo-{route_id}", route_id=route_id, trip_id=trip_id,
                                                station_id=stop_id, direction=direction, arrival_time=when,
                                                fetched_at=now))
        with transaction.atomic():
            Arrival.objects.filter(feed__startswith="demo-").delete()
            Arrival.objects.bulk_create(rows, batch_size=1000)
            for name in ("subway (demo)", "alerts (demo)", "elevators (demo)"):
                FeedStatus.objects.update_or_create(
                    name=name, defaults={"last_attempt": now, "last_success": now, "ok": True, "error": "",
                                         "entity_count": len(rows) if name.startswith("subway") else 0},
                )
