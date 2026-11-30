"""Load the MTA static subway GTFS (routes, stations, stop order, transfers).

    python manage.py load_gtfs_static                 # download from the MTA
    python manage.py load_gtfs_static --zip path.zip  # use a file you already downloaded

Run once at setup, and again whenever the MTA publishes a new schedule.
"""
import csv
import io
import zipfile
from collections import defaultdict

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from transit.models import Mode, Route, RouteStop, Station, Transfer
from transit.mta import client, feeds
from transit.mta.parsers import split_stop_id


def read_csv(archive, name):
    with archive.open(name) as raw:
        yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig"))


class Command(BaseCommand):
    help = "Load static subway GTFS into Route, Station, RouteStop and Transfer tables."

    def add_arguments(self, parser):
        parser.add_argument("--zip", help="Path to a local gtfs_subway.zip")
        parser.add_argument("--url", default=feeds.STATIC_SUBWAY_GTFS)

    def handle(self, *args, **opts):
        if opts["zip"]:
            archive = zipfile.ZipFile(opts["zip"])
        else:
            self.stdout.write(f"Downloading {opts['url']} ...")
            archive = zipfile.ZipFile(io.BytesIO(client.fetch_bytes(opts["url"])))

        names = set(archive.namelist())
        for required in ("routes.txt", "stops.txt", "trips.txt", "stop_times.txt"):
            if required not in names:
                raise CommandError(f"{required} missing from the GTFS zip")

        routes = self.build_routes(archive)
        stations = self.build_stations(archive)
        route_stops = self.build_route_stops(archive, set(stations))
        transfers = self.build_transfers(archive, set(stations)) if "transfers.txt" in names else []

        with transaction.atomic():
            RouteStop.objects.all().delete()
            Transfer.objects.all().delete()
            Route.objects.bulk_create(
                routes.values(),
                update_conflicts=True,
                unique_fields=["route_id"],
                update_fields=["mode", "short_name", "long_name", "color", "text_color", "sort_order"],
            )
            Station.objects.bulk_create(
                stations.values(),
                update_conflicts=True,
                unique_fields=["stop_id"],
                update_fields=["name", "lat", "lon"],
            )
            RouteStop.objects.bulk_create(
                [RouteStop(route_id=r, direction=d, station_id=s, sequence=i) for (r, d, s, i) in route_stops],
                batch_size=1000,
            )
            Transfer.objects.bulk_create(transfers, batch_size=1000)

        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded {len(routes)} routes, {len(stations)} stations, "
                f"{len(route_stops)} route stops, {len(transfers)} transfers."
            )
        )

    def build_routes(self, archive):
        routes = {}
        for row in read_csv(archive, "routes.txt"):
            sort = row.get("route_sort_order")
            routes[row["route_id"]] = Route(
                route_id=row["route_id"],
                mode=Mode.SUBWAY,
                short_name=row.get("route_short_name", "") or row["route_id"],
                long_name=row.get("route_long_name", ""),
                color=(row.get("route_color") or "")[:6],
                text_color=(row.get("route_text_color") or "")[:6],
                sort_order=int(sort) if sort and sort.isdigit() else None,
            )
        return routes

    def build_stations(self, archive):
        """Parent stations only (location_type = 1). Falls back to stripping N/S suffixes."""
        stations = {}
        rows = list(read_csv(archive, "stops.txt"))
        has_parents = any(r.get("location_type") == "1" for r in rows)
        for row in rows:
            if has_parents and row.get("location_type") != "1":
                continue
            stop_id, _ = split_stop_id(row["stop_id"]) if not has_parents else (row["stop_id"], "")
            if stop_id in stations:
                continue
            stations[stop_id] = Station(
                stop_id=stop_id,
                name=row.get("stop_name", ""),
                lat=float(row["stop_lat"]) if row.get("stop_lat") else None,
                lon=float(row["stop_lon"]) if row.get("stop_lon") else None,
            )
        return stations

    def build_route_stops(self, archive, station_ids):
        """For each route + direction, keep the stop order of its longest trip."""
        trip_route = {row["trip_id"]: row["route_id"] for row in read_csv(archive, "trips.txt")}
        trip_stops = defaultdict(list)
        for row in read_csv(archive, "stop_times.txt"):
            trip_stops[row["trip_id"]].append((int(row["stop_sequence"]), row["stop_id"]))

        longest = {}
        for trip_id, stops in trip_stops.items():
            route_id = trip_route.get(trip_id)
            if not route_id:
                continue
            stops.sort()
            _, direction = split_stop_id(stops[0][1])
            if direction not in ("N", "S"):
                continue
            key = (route_id, direction)
            if key not in longest or len(stops) > len(longest[key]):
                longest[key] = stops

        rows = []
        for (route_id, direction), stops in longest.items():
            seq = 0
            for _, stop_id in stops:
                station_id, _ = split_stop_id(stop_id)
                if station_id in station_ids:
                    rows.append((route_id, direction, station_id, seq))
                    seq += 1
        return rows

    def build_transfers(self, archive, station_ids):
        transfers, seen = [], set()
        for row in read_csv(archive, "transfers.txt"):
            a, _ = split_stop_id(row.get("from_stop_id", ""))
            b, _ = split_stop_id(row.get("to_stop_id", ""))
            if a == b or a not in station_ids or b not in station_ids or (a, b) in seen:
                continue
            seen.add((a, b))
            seconds = row.get("min_transfer_time")
            transfers.append(
                Transfer(
                    from_station_id=a,
                    to_station_id=b,
                    min_transfer_seconds=int(seconds) if seconds and seconds.isdigit() else None,
                )
            )
        return transfers
