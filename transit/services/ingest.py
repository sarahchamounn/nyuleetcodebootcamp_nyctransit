"""Write parsed feed data into the database. Called by the `poll_feeds` command."""
import logging
from contextlib import contextmanager

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from transit.models import Arrival, Equipment, EquipmentOutage, FeedStatus, ServiceAlert, Station
from transit.mta import client, feeds, parsers

log = logging.getLogger("transit.ingest")


@contextmanager
def track_feed(name):
    """Record success/failure of one feed refresh in FeedStatus without stopping the poller."""
    status, _ = FeedStatus.objects.get_or_create(name=name)
    status.last_attempt = timezone.now()
    result = {"count": 0}
    try:
        yield result
    except Exception as exc:  # keep polling other feeds even if one fails
        status.ok = False
        status.error = str(exc)[:2000]
        log.warning("feed %s failed: %s", name, exc)
    else:
        status.ok = True
        status.error = ""
        status.last_success = timezone.now()
        status.entity_count = result["count"]
        log.info("feed %s ok (%s rows)", name, result["count"])
    finally:
        status.save()


def save_arrivals(feed_name, rows, fetched_at=None):
    fetched_at = fetched_at or timezone.now()
    objs = [Arrival(feed=feed_name, fetched_at=fetched_at, **row) for row in rows]
    with transaction.atomic():
        Arrival.objects.filter(feed=feed_name).delete()
        Arrival.objects.bulk_create(objs, batch_size=1000)
    return len(objs)


def ingest_subway_feed(name, url):
    with track_feed(f"subway:{name}") as result:
        feed = client.fetch_gtfs_rt(url)
        rows = parsers.parse_trip_updates(feed)
        result["count"] = save_arrivals(name, rows)


def save_alerts(rows):
    seen = set()
    with transaction.atomic():
        for row in rows:
            seen.add(row["alert_id"])
            alert_id = row.pop("alert_id")
            ServiceAlert.objects.update_or_create(alert_id=alert_id, defaults=row)
        # Alerts that disappeared from the feed are over.
        ServiceAlert.objects.exclude(alert_id__in=seen).delete()
    return len(seen)


def ingest_alerts():
    with track_feed("alerts") as result:
        rows = parsers.parse_alerts(client.fetch_json(feeds.ALERTS_ALL))
        result["count"] = save_alerts(rows)


def _match_station(stop_ids, known):
    for stop_id in stop_ids:
        if stop_id in known:
            return stop_id
    return None


def save_equipment(rows):
    known = set(Station.objects.values_list("stop_id", flat=True))
    with transaction.atomic():
        for row in rows:
            equipment_id = row.pop("equipment_id")
            row["station_id"] = _match_station(row["gtfs_stop_ids"], known)
            Equipment.objects.update_or_create(equipment_id=equipment_id, defaults=row)
    return len(rows)


def save_outages(rows):
    equipment = {e.equipment_id: e for e in Equipment.objects.all()}
    objs = []
    for row in rows:
        row = dict(row)
        code = row.pop("equipment_id")
        eq = equipment.get(code)
        objs.append(
            EquipmentOutage(equipment_code=code, equipment=eq, station_id=eq.station_id if eq else None, **row)
        )
    with transaction.atomic():
        EquipmentOutage.objects.all().delete()
        EquipmentOutage.objects.bulk_create(objs)
    return len(objs)


def ingest_elevators(refresh_equipment=False):
    if refresh_equipment or not Equipment.objects.exists():
        with track_feed("elevators:equipment") as result:
            result["count"] = save_equipment(parsers.parse_equipment_list(client.fetch_json(feeds.ENE_EQUIPMENT)))
    with track_feed("elevators:outages") as result:
        current = parsers.parse_outages(client.fetch_json(feeds.ENE_CURRENT))
        upcoming = parsers.parse_outages(client.fetch_json(feeds.ENE_UPCOMING))
        for row in upcoming:
            row["is_upcoming"] = True
        result["count"] = save_outages(current + upcoming)


def ingest_bus():
    """Bus arrivals from MTA Bus Time. Skipped (not an error) when no key is configured."""
    if not settings.MTA_BUS_TIME_KEY:
        log.info("bus feed skipped: MTA_BUS_TIME_KEY not set")
        return
    with track_feed("bus") as result:
        feed = client.fetch_gtfs_rt(feeds.BUS_TIME_TRIP_UPDATES, params={"key": settings.MTA_BUS_TIME_KEY})
        rows = parsers.parse_bus_trip_updates(feed)
        result["count"] = save_arrivals("bus", rows)


def run_cycle(only=None, refresh_equipment=False):
    """One full refresh of every live feed."""
    only = set(only or ["subway", "bus", "alerts", "elevators"])
    if "subway" in only:
        for name, url in feeds.SUBWAY_FEEDS.items():
            ingest_subway_feed(name, url)
    if "bus" in only:
        ingest_bus()
    if "alerts" in only:
        ingest_alerts()
    if "elevators" in only:
        ingest_elevators(refresh_equipment=refresh_equipment)
