"""Database schema for NYC Transit Live.

Three groups of tables:
  * Static reference data (loaded from MTA static GTFS): Route, Station, RouteStop, Transfer
  * Live snapshots (refreshed by the poller):            Arrival, ServiceAlert, Equipment,
                                                          EquipmentOutage, FeedStatus
  * User data (linked to Firebase Auth):                  UserProfile, Favorite
"""
from django.db import models
from django.db.models import Q


class Mode(models.TextChoices):
    SUBWAY = "subway", "Subway"
    BUS = "bus", "Bus"
    OTHER = "other", "Other"


class Direction(models.TextChoices):
    NORTH = "N", "Northbound / Uptown"
    SOUTH = "S", "Southbound / Downtown"


# --------------------------------------------------------------------------
# Static reference data
# --------------------------------------------------------------------------
class Route(models.Model):
    route_id = models.CharField(primary_key=True, max_length=32)  # "A", "6X", "M15"
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.SUBWAY)
    short_name = models.CharField(max_length=32, blank=True)
    long_name = models.CharField(max_length=255, blank=True)
    color = models.CharField(max_length=6, blank=True)  # hex without '#'
    text_color = models.CharField(max_length=6, blank=True)
    sort_order = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ["sort_order", "route_id"]

    def __str__(self):
        return self.short_name or self.route_id


class Station(models.Model):
    """A parent station from stops.txt, e.g. A27 = 42 St-Port Authority (A/C/E)."""

    stop_id = models.CharField(primary_key=True, max_length=32)
    name = models.CharField(max_length=255)
    lat = models.FloatField(null=True, blank=True)
    lon = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.stop_id})"


class RouteStop(models.Model):
    """Ordered stops of a route in one direction (from its longest scheduled trip).

    Used for the map's route lines and for route planning.
    """

    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="route_stops")
    station = models.ForeignKey(Station, on_delete=models.CASCADE, related_name="route_stops")
    direction = models.CharField(max_length=1, choices=Direction.choices)
    sequence = models.PositiveIntegerField()

    class Meta:
        ordering = ["route", "direction", "sequence"]
        constraints = [
            models.UniqueConstraint(fields=["route", "direction", "sequence"], name="uniq_route_dir_seq"),
        ]
        indexes = [models.Index(fields=["station"])]


class Transfer(models.Model):
    """Walking transfer between two different stations (from transfers.txt)."""

    from_station = models.ForeignKey(Station, on_delete=models.CASCADE, related_name="transfers_out")
    to_station = models.ForeignKey(Station, on_delete=models.CASCADE, related_name="transfers_in")
    min_transfer_seconds = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["from_station", "to_station"], name="uniq_transfer"),
        ]


# --------------------------------------------------------------------------
# Live snapshots
# --------------------------------------------------------------------------
class Arrival(models.Model):
    """One predicted arrival of a trip at a station. Replaced per feed on every poll.

    route_id / station_id are plain strings (not foreign keys) so live data still saves
    even if the static GTFS hasn't been loaded or is slightly out of date.
    """

    feed = models.CharField(max_length=32, db_index=True)  # "ace", "bdfm", ...
    route_id = models.CharField(max_length=32)
    trip_id = models.CharField(max_length=128)
    station_id = models.CharField(max_length=32)
    # Subway: "N"/"S". Bus: GTFS direction_id "0"/"1" (bus stops have no N/S suffix).
    direction = models.CharField(max_length=1, blank=True)
    arrival_time = models.DateTimeField()
    fetched_at = models.DateTimeField()

    class Meta:
        ordering = ["arrival_time"]
        indexes = [models.Index(fields=["station_id", "arrival_time"])]


class ServiceAlert(models.Model):
    alert_id = models.CharField(primary_key=True, max_length=255)
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.SUBWAY)
    alert_type = models.CharField(max_length=128, blank=True)  # "Delays", "Planned - Part Suspended", ...
    header = models.TextField(blank=True)
    description = models.TextField(blank=True)
    translations = models.JSONField(default=dict, blank=True)  # {"en": "...", "es": "...", ...}
    route_ids = models.JSONField(default=list, blank=True)
    stop_ids = models.JSONField(default=list, blank=True)
    active_start = models.DateTimeField(null=True, blank=True)
    active_end = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-active_start"]


class Equipment(models.Model):
    """Every elevator / escalator in the system (from the equipment list feed)."""

    class Kind(models.TextChoices):
        ELEVATOR = "EL", "Elevator"
        ESCALATOR = "ES", "Escalator"

    equipment_id = models.CharField(primary_key=True, max_length=32)
    equipment_type = models.CharField(max_length=2, choices=Kind.choices)
    station_name = models.CharField(max_length=255, blank=True)
    serving = models.TextField(blank=True)
    ada = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    gtfs_stop_ids = models.JSONField(default=list, blank=True)
    station = models.ForeignKey(Station, null=True, blank=True, on_delete=models.SET_NULL, related_name="equipment")


class EquipmentOutage(models.Model):
    equipment_code = models.CharField(max_length=32, db_index=True)  # MTA equipment number, e.g. "EL123"
    equipment = models.ForeignKey(Equipment, null=True, blank=True, on_delete=models.SET_NULL, related_name="outages")
    station = models.ForeignKey(Station, null=True, blank=True, on_delete=models.SET_NULL, related_name="outages")
    equipment_type = models.CharField(max_length=2, choices=Equipment.Kind.choices, blank=True)
    station_name = models.CharField(max_length=255, blank=True)
    serving = models.TextField(blank=True)
    ada = models.BooleanField(default=False)
    reason = models.CharField(max_length=255, blank=True)
    outage_start = models.DateTimeField(null=True, blank=True)
    estimated_return = models.DateTimeField(null=True, blank=True)
    is_upcoming = models.BooleanField(default=False)
    is_maintenance = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["station_name", "equipment_code"]


class FeedStatus(models.Model):
    """Health of each upstream feed, so the API can report how fresh its data is."""

    name = models.CharField(primary_key=True, max_length=64)
    last_attempt = models.DateTimeField(null=True, blank=True)
    last_success = models.DateTimeField(null=True, blank=True)
    ok = models.BooleanField(default=False)
    entity_count = models.IntegerField(default=0)
    error = models.TextField(blank=True)


# --------------------------------------------------------------------------
# User data
# --------------------------------------------------------------------------
class UserProfile(models.Model):
    firebase_uid = models.CharField(max_length=128, unique=True)
    email = models.EmailField(blank=True)
    preferred_language = models.CharField(max_length=10, default="en")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.email or self.firebase_uid


class Favorite(models.Model):
    """A saved station OR a saved route (exactly one is set)."""

    user = models.ForeignKey(UserProfile, on_delete=models.CASCADE, related_name="favorites")
    station = models.ForeignKey(Station, null=True, blank=True, on_delete=models.CASCADE)
    route = models.ForeignKey(Route, null=True, blank=True, on_delete=models.CASCADE)
    notify_on_alerts = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(Q(station__isnull=False, route__isnull=True) | Q(station__isnull=True, route__isnull=False)),
                name="favorite_station_xor_route",
            ),
            models.UniqueConstraint(fields=["user", "station"], condition=Q(station__isnull=False), name="uniq_fav_station"),
            models.UniqueConstraint(fields=["user", "route"], condition=Q(route__isnull=False), name="uniq_fav_route"),
        ]
