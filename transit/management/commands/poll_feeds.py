"""Live transit updates: poll MTA real-time feeds and store a fresh snapshot.

    python manage.py poll_feeds            # loop forever (every POLL_INTERVAL_SECONDS)
    python manage.py poll_feeds --once     # one refresh, then exit (good for cron / testing)
    python manage.py poll_feeds --only subway alerts
"""
import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from transit.services.ingest import run_cycle

EQUIPMENT_REFRESH_SECONDS = 6 * 60 * 60  # the equipment list rarely changes


class Command(BaseCommand):
    help = "Poll MTA real-time feeds (subway + bus arrivals, service alerts, elevator/escalator outages)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--interval", type=int, default=settings.POLL_INTERVAL_SECONDS)
        parser.add_argument("--only", nargs="+", choices=["subway", "bus", "alerts", "elevators"])

    def handle(self, *args, **opts):
        last_equipment_refresh = 0.0
        while True:
            started = time.monotonic()
            refresh_equipment = started - last_equipment_refresh > EQUIPMENT_REFRESH_SECONDS
            run_cycle(only=opts["only"], refresh_equipment=refresh_equipment)
            if refresh_equipment:
                last_equipment_refresh = started
            took = time.monotonic() - started
            self.stdout.write(f"[{timezone.localtime():%H:%M:%S}] refresh done in {took:.1f}s")
            if opts["once"]:
                return
            time.sleep(max(1.0, opts["interval"] - took))
