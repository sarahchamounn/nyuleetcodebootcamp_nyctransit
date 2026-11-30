"""Turn raw MTA feed payloads into plain dicts. Pure functions: no database, no network,
so they're easy to unit-test with sample data."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

NYC = ZoneInfo("America/New_York")


def _from_epoch(seconds):
    if not seconds:
        return None
    return datetime.fromtimestamp(int(seconds), tz=timezone.utc)


def split_stop_id(stop_id):
    """'A27N' -> ('A27', 'N'). Subway platform stop IDs end in N or S for direction."""
    if stop_id and stop_id[-1] in ("N", "S") and len(stop_id) > 1:
        return stop_id[:-1], stop_id[-1]
    return stop_id, ""


# --------------------------------------------------------------------------
# Subway trip updates (GTFS-realtime protobuf)
# --------------------------------------------------------------------------
def parse_trip_updates(feed, now=None, keep_past_seconds=60):
    """Yield one dict per future stop arrival in a decoded FeedMessage."""
    now = now or datetime.now(timezone.utc)
    cutoff = now.timestamp() - keep_past_seconds
    rows = []
    for entity in feed.entity:
        if not entity.HasField("trip_update"):
            continue
        trip = entity.trip_update.trip
        for stu in entity.trip_update.stop_time_update:
            when = 0
            if stu.HasField("arrival") and stu.arrival.time:
                when = stu.arrival.time
            elif stu.HasField("departure") and stu.departure.time:
                when = stu.departure.time
            if not when or when < cutoff:
                continue
            station_id, direction = split_stop_id(stu.stop_id)
            rows.append(
                {
                    "route_id": trip.route_id,
                    "trip_id": trip.trip_id,
                    "station_id": station_id,
                    "direction": direction,
                    "arrival_time": _from_epoch(when),
                }
            )
    return rows


# --------------------------------------------------------------------------
# Service alerts (GTFS-realtime alerts as JSON)
# --------------------------------------------------------------------------
AGENCY_MODE = {"MTASBWY": "subway", "MTA NYCT": "bus", "MTABC": "bus"}


def _translations(text_block):
    """{'translation': [{'text': .., 'language': 'en'}, ...]} -> {'en': .., 'es': ..}.
    Plain text wins over the '-html' variants."""
    out = {}
    for item in (text_block or {}).get("translation", []):
        lang = (item.get("language") or "en").lower()
        text = item.get("text") or ""
        if lang.endswith("-html"):
            out.setdefault(lang[:-5], text)
        else:
            out[lang] = text
    return out


def parse_alerts(payload, now=None):
    now_ts = (now or datetime.now(timezone.utc)).timestamp()
    rows = []
    for entity in (payload or {}).get("entity", []):
        alert = entity.get("alert") or {}
        mercury = alert.get("transit_realtime.mercury_alert") or {}
        informed = alert.get("informed_entity") or []

        route_ids = sorted({ie["route_id"] for ie in informed if ie.get("route_id")})
        stop_ids = sorted({split_stop_id(ie["stop_id"])[0] for ie in informed if ie.get("stop_id")})
        agencies = {ie.get("agency_id") for ie in informed if ie.get("agency_id")}
        mode = "other"
        for agency in agencies:
            if agency in AGENCY_MODE:
                mode = AGENCY_MODE[agency]
                break

        periods = alert.get("active_period") or []
        is_active = not periods
        start = end = None
        for period in periods:
            p_start = int(period.get("start") or 0)
            p_end = int(period.get("end") or 0)
            if p_start <= now_ts and (not p_end or now_ts < p_end):
                is_active, start, end = True, p_start, p_end
                break
        if start is None and periods:  # not active now: keep the next upcoming window
            upcoming = [p for p in periods if int(p.get("start") or 0) > now_ts]
            chosen = min(upcoming, key=lambda p: int(p.get("start") or 0)) if upcoming else periods[0]
            start, end = int(chosen.get("start") or 0), int(chosen.get("end") or 0)

        header = _translations(alert.get("header_text"))
        description = _translations(alert.get("description_text"))
        rows.append(
            {
                "alert_id": str(entity.get("id")),
                "mode": mode,
                "alert_type": mercury.get("alert_type", ""),
                "header": header.get("en", next(iter(header.values()), "")),
                "description": description.get("en", next(iter(description.values()), "")),
                "translations": header,
                "route_ids": route_ids,
                "stop_ids": stop_ids,
                "active_start": _from_epoch(start),
                "active_end": _from_epoch(end),
                "is_active": is_active,
            }
        )
    return rows


# --------------------------------------------------------------------------
# Elevators & escalators (JSON)
# --------------------------------------------------------------------------
def _yes(value):
    return str(value or "").strip().upper() in {"Y", "YES", "TRUE", "1"}


def _parse_local_datetime(text):
    if not text:
        return None
    for fmt in ("%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %I:%M %p", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text.strip(), fmt).replace(tzinfo=NYC)
        except ValueError:
            continue
    return None


def _as_list(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):  # some versions wrap the list
        for value in payload.values():
            if isinstance(value, list):
                return value
    return []


def parse_equipment_list(payload):
    rows = []
    for item in _as_list(payload):
        equipment_id = (item.get("equipmentno") or item.get("equipment") or "").strip()
        if not equipment_id:
            continue
        stop_field = next((v for k, v in item.items() if "gtfsstopid" in k.lower() and v), "")
        stop_ids = [s.strip() for s in str(stop_field).replace(";", "/").split("/") if s.strip()]
        rows.append(
            {
                "equipment_id": equipment_id,
                "equipment_type": (item.get("equipmenttype") or "").strip().upper()[:2],
                "station_name": (item.get("station") or "").strip(),
                "serving": (item.get("serving") or "").strip(),
                "ada": _yes(item.get("ADA") or item.get("ada")),
                "is_active": _yes(item.get("isactive", "Y")),
                "gtfs_stop_ids": stop_ids,
            }
        )
    return rows


def parse_outages(payload):
    rows = []
    for item in _as_list(payload):
        equipment_id = (item.get("equipment") or item.get("equipmentno") or "").strip()
        if not equipment_id:
            continue
        rows.append(
            {
                "equipment_id": equipment_id,
                "equipment_type": (item.get("equipmenttype") or "").strip().upper()[:2],
                "station_name": (item.get("station") or "").strip(),
                "serving": (item.get("serving") or "").strip(),
                "ada": _yes(item.get("ADA") or item.get("ada")),
                "reason": (item.get("reason") or "").strip(),
                "outage_start": _parse_local_datetime(item.get("outagedate")),
                "estimated_return": _parse_local_datetime(item.get("estimatedreturntoservice")),
                "is_upcoming": _yes(item.get("isupcomingoutage")),
                "is_maintenance": _yes(item.get("ismaintenanceoutage")),
            }
        )
    return rows


# --------------------------------------------------------------------------
# MTA Bus Time trip updates (GTFS-realtime protobuf, needs MTA_BUS_TIME_KEY)
# --------------------------------------------------------------------------
def parse_bus_trip_updates(feed, now=None, keep_past_seconds=60):
    """Like parse_trip_updates, but for buses.

    Bus stop IDs are plain numbers (e.g. "401921") with no N/S suffix, so the
    direction comes from the trip's direction_id (0 or 1) and is kept as "0"/"1".
    """
    now = now or datetime.now(timezone.utc)
    cutoff = now.timestamp() - keep_past_seconds
    rows = []
    for entity in feed.entity:
        if not entity.HasField("trip_update"):
            continue
        trip = entity.trip_update.trip
        direction = str(trip.direction_id) if trip.HasField("direction_id") else ""
        for stu in entity.trip_update.stop_time_update:
            when = 0
            if stu.HasField("arrival") and stu.arrival.time:
                when = stu.arrival.time
            elif stu.HasField("departure") and stu.departure.time:
                when = stu.departure.time
            if not when or when < cutoff or not stu.stop_id:
                continue
            rows.append(
                {
                    "route_id": trip.route_id,
                    "trip_id": trip.trip_id,
                    "station_id": stu.stop_id,
                    "direction": direction,
                    "arrival_time": _from_epoch(when),
                }
            )
    return rows
