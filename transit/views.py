"""JSON API for the frontend. All endpoints live under /api/ (see transit/urls.py)."""
import json
import math
from collections import defaultdict

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods

from transit.auth import firebase_user_required
from transit.models import (
    Arrival,
    EquipmentOutage,
    Favorite,
    FeedStatus,
    Mode,
    Route,
    RouteStop,
    ServiceAlert,
    Station,
)
from transit.services import route_planner
from transit.services.status import line_statuses


def _error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def _iso(dt):
    return dt.isoformat() if dt else None


def _station_dict(station):
    return {"stop_id": station.stop_id, "name": station.name, "lat": station.lat, "lon": station.lon}


def _alert_dict(alert, lang="en"):
    return {
        "id": alert.alert_id,
        "mode": alert.mode,
        "type": alert.alert_type,
        "header": alert.translations.get(lang) or alert.header,
        "description": alert.description,
        "routes": alert.route_ids,
        "stops": alert.stop_ids,
        "active_start": _iso(alert.active_start),
        "active_end": _iso(alert.active_end),
        "is_active": alert.is_active,
        "languages": sorted(alert.translations),
    }


def _outage_dict(outage):
    return {
        "equipment": outage.equipment_code,
        "type": outage.get_equipment_type_display() if outage.equipment_type else "",
        "station_name": outage.station_name,
        "stop_id": outage.station_id,
        "serving": outage.serving,
        "ada": outage.ada,
        "reason": outage.reason,
        "outage_start": _iso(outage.outage_start),
        "estimated_return": _iso(outage.estimated_return),
        "upcoming": outage.is_upcoming,
    }


# --------------------------------------------------------------------------
@require_GET
def health(request):
    """How fresh is each feed? Useful for the demo and for debugging the poller."""
    feeds = [
        {
            "name": f.name,
            "ok": f.ok,
            "last_success": _iso(f.last_success),
            "rows": f.entity_count,
            "error": f.error or None,
        }
        for f in FeedStatus.objects.order_by("name")
    ]
    return JsonResponse({"server_time": _iso(timezone.now()), "feeds": feeds})


@require_GET
def status(request):
    """Service Status Dashboard: one status per subway line."""
    data = cache.get("line_status")
    if data is None:
        data = {"updated_at": _iso(timezone.now()), "lines": line_statuses()}
        cache.set("line_status", data, settings.STATUS_CACHE_SECONDS)
    return JsonResponse(data)


@require_GET
def routes(request):
    items = [
        {"route_id": r.route_id, "name": r.short_name, "long_name": r.long_name, "color": r.color, "mode": r.mode}
        for r in Route.objects.all()
    ]
    return JsonResponse({"routes": items})


@require_GET
def route_stops(request, route_id):
    """Ordered stations on a route — used to draw route lines on the map."""
    direction = request.GET.get("direction", "N")
    stops = (
        RouteStop.objects.filter(route_id=route_id, direction=direction)
        .select_related("station")
        .order_by("sequence")
    )
    return JsonResponse(
        {"route_id": route_id, "direction": direction, "stations": [_station_dict(rs.station) for rs in stops]}
    )


@require_GET
def stations(request):
    query = request.GET.get("q", "").strip()
    qs = Station.objects.all()
    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(stop_id__iexact=query))
    return JsonResponse({"stations": [_station_dict(s) for s in qs[:50]]})


def _routes_at(stop_id):
    ids = set(RouteStop.objects.filter(station_id=stop_id).values_list("route_id", flat=True))
    return [
        {"route_id": r.route_id, "name": r.short_name or r.route_id, "color": r.color}
        for r in Route.objects.filter(route_id__in=ids)
    ]


@require_GET
def arrivals(request):
    """Next trains at a station, grouped by direction."""
    stop_id = request.GET.get("stop", "").strip()
    if not stop_id:
        return _error("Query parameter 'stop' is required, e.g. /api/arrivals?stop=A27")
    station = Station.objects.filter(stop_id=stop_id).first()
    try:
        limit = max(1, min(int(request.GET.get("limit", 8)), 30))
    except ValueError:
        return _error("'limit' must be a number")
    now = timezone.now()

    upcoming = (
        Arrival.objects.filter(station_id=stop_id, arrival_time__gte=now)
        .exclude(feed="bus")
        .order_by("arrival_time")
    )
    grouped = defaultdict(list)
    for arrival in upcoming:
        bucket = grouped[arrival.direction or "?"]
        if len(bucket) < limit:
            bucket.append(
                {
                    "route_id": arrival.route_id,
                    "trip_id": arrival.trip_id,
                    "arrival_time": _iso(arrival.arrival_time),
                    "minutes_away": max(0, int((arrival.arrival_time - now).total_seconds() // 60)),
                }
            )
    oldest_fetch = upcoming.order_by("fetched_at").values_list("fetched_at", flat=True).first()
    station_payload = _station_dict(station) if station else {"stop_id": stop_id, "name": None}
    station_payload["routes"] = _routes_at(stop_id)
    return JsonResponse(
        {
            "station": station_payload,
            "northbound": grouped.get("N", []),
            "southbound": grouped.get("S", []),
            "data_as_of": _iso(oldest_fetch),
            "elevator_outages": EquipmentOutage.objects.filter(station_id=stop_id, is_upcoming=False).count(),
        }
    )


@require_GET
def alerts(request):
    qs = ServiceAlert.objects.all()
    if request.GET.get("active", "true").lower() != "false":
        qs = qs.filter(is_active=True)
    if mode := request.GET.get("mode"):
        qs = qs.filter(mode=mode)
    items = list(qs)
    if route := request.GET.get("route"):
        items = [a for a in items if route in a.route_ids]  # JSON list filter works on every DB backend
    if stop := request.GET.get("stop"):
        items = [a for a in items if stop in a.stop_ids]
    lang = request.GET.get("lang", "en")
    return JsonResponse({"alerts": [_alert_dict(a, lang) for a in items]})


@require_GET
def accessibility(request):
    """Elevator & escalator outages, optionally for one station."""
    qs = EquipmentOutage.objects.all()
    if stop := request.GET.get("stop"):
        qs = qs.filter(station_id=stop)
    if request.GET.get("include_upcoming", "false").lower() != "true":
        qs = qs.filter(is_upcoming=False)
    if request.GET.get("ada_only", "false").lower() == "true":
        qs = qs.filter(ada=True)
    return JsonResponse({"outages": [_outage_dict(o) for o in qs]})


@require_GET
def plan_route(request):
    """Route planning between two stations: /api/route?from=A27&to=R16"""
    origin, destination = request.GET.get("from", "").strip(), request.GET.get("to", "").strip()
    if not origin or not destination:
        return _error("Query parameters 'from' and 'to' are required (station stop IDs)")
    names = dict(Station.objects.filter(stop_id__in=[origin, destination]).values_list("stop_id", "name"))
    missing = [s for s in (origin, destination) if s not in names]
    if missing:
        return _error(f"Unknown station(s): {', '.join(missing)}", status=404)

    options = route_planner.plan(origin, destination)
    all_ids = {leg[k] for o in options for leg in o["legs"] for k in ("from_station", "to_station")}
    station_names = dict(Station.objects.filter(stop_id__in=all_ids).values_list("stop_id", "name"))
    now = timezone.now()
    for option in options:
        for leg in option["legs"]:
            leg["from_name"] = station_names.get(leg["from_station"])
            leg["to_name"] = station_names.get(leg["to_station"])
        first = option["legs"][0]
        nxt = (
            Arrival.objects.filter(
                station_id=first["from_station"],
                route_id=first["route_id"],
                direction=first["direction"],
                arrival_time__gte=now,
            )
            .order_by("arrival_time")
            .first()
        )
        option["next_departure"] = _iso(nxt.arrival_time) if nxt else None
    return JsonResponse({"from": names[origin], "to": names[destination], "options": options})


# --------------------------------------------------------------------------
# Favorites (requires Firebase login)
# --------------------------------------------------------------------------
def _favorite_dict(fav):
    return {
        "id": fav.id,
        "kind": "station" if fav.station_id else "route",
        "station": _station_dict(fav.station) if fav.station_id else None,
        "route_id": fav.route_id,
        "notify_on_alerts": fav.notify_on_alerts,
    }


@csrf_exempt
@require_http_methods(["GET", "POST"])
@firebase_user_required
def favorites(request):
    profile = request.profile
    if request.method == "GET":
        favs = profile.favorites.select_related("station").order_by("created_at")
        return JsonResponse({"favorites": [_favorite_dict(f) for f in favs]})

    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return _error("Body must be JSON")
    station_id, route_id = body.get("station"), body.get("route")
    if bool(station_id) == bool(route_id):
        return _error("Send exactly one of 'station' or 'route'")
    if station_id and not Station.objects.filter(stop_id=station_id).exists():
        return _error("Unknown station", status=404)
    if route_id and not Route.objects.filter(route_id=route_id).exists():
        return _error("Unknown route", status=404)
    try:
        with transaction.atomic():
            fav = Favorite.objects.create(
                user=profile,
                station_id=station_id,
                route_id=route_id,
                notify_on_alerts=bool(body.get("notify_on_alerts", True)),
            )
    except IntegrityError:
        return _error("Already in favorites", status=409)
    return JsonResponse(_favorite_dict(fav), status=201)


@csrf_exempt
@require_http_methods(["DELETE"])
@firebase_user_required
def favorite_detail(request, favorite_id):
    deleted, _ = Favorite.objects.filter(id=favorite_id, user=request.profile).delete()
    if not deleted:
        return _error("Not found", status=404)
    return HttpResponse(status=204)


@require_GET
@firebase_user_required
def my_alerts(request):
    """Active alerts affecting the user's favorite routes and stations (feeds notifications)."""
    favs = request.profile.favorites.filter(notify_on_alerts=True)
    route_ids = {f.route_id for f in favs if f.route_id}
    station_ids = {f.station_id for f in favs if f.station_id}
    station_routes = set(
        RouteStop.objects.filter(station_id__in=station_ids).values_list("route_id", flat=True)
    )
    watch_routes = route_ids | station_routes
    hits = [
        a
        for a in ServiceAlert.objects.filter(is_active=True)
        if watch_routes.intersection(a.route_ids) or station_ids.intersection(a.stop_ids)
    ]
    lang = request.GET.get("lang", request.profile.preferred_language)
    return JsonResponse({"alerts": [_alert_dict(a, lang) for a in hits]})


# --------------------------------------------------------------------------
# Added for the final release
# --------------------------------------------------------------------------
MAP_CACHE_SECONDS = 60 * 60


@require_GET
def map_data(request):
    """Everything the map needs in one call: every subway line with its ordered stations."""
    data = cache.get("map_data")
    if data is None:
        stations = {s.stop_id: s for s in Station.objects.all()}
        lines = []
        for route in Route.objects.filter(mode=Mode.SUBWAY):
            stops = (
                RouteStop.objects.filter(route=route, direction="N").order_by("sequence").values_list("station_id", flat=True)
            )
            lines.append(
                {
                    "route_id": route.route_id,
                    "name": route.short_name or route.route_id,
                    "color": route.color,
                    "stations": list(stops),
                }
            )
        served = defaultdict(set)
        for route_id, station_id in RouteStop.objects.values_list("route_id", "station_id"):
            served[station_id].add(route_id)
        data = {
            "lines": lines,
            "stations": [
                {**_station_dict(s), "routes": sorted(served.get(s.stop_id, []))}
                for s in stations.values()
                if s.lat is not None and s.lon is not None
            ],
        }
        cache.set("map_data", data, MAP_CACHE_SECONDS)
    outages = set(
        EquipmentOutage.objects.filter(is_upcoming=False, station__isnull=False).values_list("station_id", flat=True)
    )
    return JsonResponse({**data, "stations_with_outages": sorted(outages)})


def _distance_m(lat1, lon1, lat2, lon2):
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


@require_GET
def nearby(request):
    """Closest stations to a point: /api/stations/nearby?lat=40.75&lon=-73.98&limit=5"""
    try:
        lat, lon = float(request.GET["lat"]), float(request.GET["lon"])
        limit = max(1, min(int(request.GET.get("limit", 5)), 20))
    except (KeyError, ValueError):
        return _error("Query parameters 'lat' and 'lon' are required numbers")
    # Pre-filter to a ~3 km box so this stays fast on the full station list.
    box = 0.03
    candidates = Station.objects.filter(lat__range=(lat - box, lat + box), lon__range=(lon - box, lon + box))
    if not candidates.exists():
        candidates = Station.objects.exclude(lat__isnull=True)
    ranked = sorted(
        ((_distance_m(lat, lon, s.lat, s.lon), s) for s in candidates if s.lat is not None),
        key=lambda pair: pair[0],
    )[:limit]
    return JsonResponse(
        {"stations": [{**_station_dict(s), "distance_m": round(d), "routes": _routes_at(s.stop_id)} for d, s in ranked]}
    )


@require_GET
def bus_arrivals(request):
    """Next buses at a bus stop (MTA Bus Time stop code): /api/bus/arrivals?stop=401921"""
    stop_id = request.GET.get("stop", "").strip()
    if not stop_id:
        return _error("Query parameter 'stop' is required (a Bus Time stop code)")
    now = timezone.now()
    upcoming = Arrival.objects.filter(feed="bus", station_id=stop_id, arrival_time__gte=now).order_by("arrival_time")
    by_route = defaultdict(list)
    for arrival in upcoming[:60]:
        if len(by_route[arrival.route_id]) < 4:
            by_route[arrival.route_id].append(
                {
                    "trip_id": arrival.trip_id,
                    "direction": arrival.direction,
                    "arrival_time": _iso(arrival.arrival_time),
                    "minutes_away": max(0, int((arrival.arrival_time - now).total_seconds() // 60)),
                }
            )
    feed = FeedStatus.objects.filter(name="bus").first()
    return JsonResponse(
        {
            "stop": stop_id,
            "routes": [{"route_id": r, "arrivals": items} for r, items in sorted(by_route.items())],
            "bus_feed_enabled": bool(settings.MTA_BUS_TIME_KEY),
            "data_as_of": _iso(feed.last_success) if feed else None,
        }
    )


SUPPORTED_LANGUAGES = {"en", "es", "zh", "ru", "ko", "ht"}


@csrf_exempt
@require_http_methods(["GET", "PATCH"])
@firebase_user_required
def me(request):
    """The signed-in user's profile. PATCH {"preferred_language": "es"} to change language."""
    profile = request.profile
    if request.method == "PATCH":
        try:
            body = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return _error("Body must be JSON")
        lang = body.get("preferred_language")
        if lang is not None:
            if lang not in SUPPORTED_LANGUAGES:
                return _error(f"Unsupported language. Use one of: {', '.join(sorted(SUPPORTED_LANGUAGES))}")
            profile.preferred_language = lang
            profile.save(update_fields=["preferred_language"])
    return JsonResponse(
        {
            "uid": profile.firebase_uid,
            "email": profile.email,
            "preferred_language": profile.preferred_language,
            "favorites": profile.favorites.count(),
        }
    )
