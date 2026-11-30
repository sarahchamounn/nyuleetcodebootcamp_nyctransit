"""Every MTA endpoint the backend uses, in one place (Week 1 exploration result)."""

BASE = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/"

# Subway real-time arrivals: GTFS-realtime protobuf, split into line groups.
SUBWAY_FEEDS = {
    "123456s": BASE + "nyct%2Fgtfs",
    "ace": BASE + "nyct%2Fgtfs-ace",
    "bdfm": BASE + "nyct%2Fgtfs-bdfm",
    "g": BASE + "nyct%2Fgtfs-g",
    "jz": BASE + "nyct%2Fgtfs-jz",
    "l": BASE + "nyct%2Fgtfs-l",
    "nqrw": BASE + "nyct%2Fgtfs-nqrw",
    "7": BASE + "nyct%2Fgtfs-7",
    "si": BASE + "nyct%2Fgtfs-si",
}

# Service alerts: GTFS-realtime alerts rendered as JSON (includes MTA "mercury" extension).
ALERTS_ALL = BASE + "camsys%2Fall-alerts.json"
ALERTS_SUBWAY = BASE + "camsys%2Fsubway-alerts.json"
ALERTS_BUS = BASE + "camsys%2Fbus-alerts.json"

# Elevator & escalator ("ENE") feeds: JSON.
ENE_CURRENT = BASE + "nyct%2Fnyct_ene.json"
ENE_UPCOMING = BASE + "nyct%2Fnyct_ene_upcoming.json"
ENE_EQUIPMENT = BASE + "nyct%2Fnyct_ene_equipments.json"

# Static subway GTFS (stations, routes, scheduled trips). Updated by the MTA a few times a year.
STATIC_SUBWAY_GTFS = "https://rrgtfsfeeds.s3.amazonaws.com/gtfs_subway.zip"

# MTA Bus Time GTFS-realtime (requires MTA_BUS_TIME_KEY as ?key=...).
BUS_TIME_TRIP_UPDATES = "https://gtfsrt.prod.obanyc.com/tripUpdates"
BUS_TIME_VEHICLE_POSITIONS = "https://gtfsrt.prod.obanyc.com/vehiclePositions"
