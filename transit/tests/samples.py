"""Small hand-made payloads shaped like the real MTA feeds, so tests run offline."""
import io
import zipfile
from datetime import datetime, timezone

from google.transit import gtfs_realtime_pb2

NOW = datetime(2026, 10, 26, 14, 0, tzinfo=timezone.utc)
NOW_TS = int(NOW.timestamp())


def trip_update_feed(now_ts=NOW_TS):
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.header.gtfs_realtime_version = "1.0"
    feed.header.timestamp = now_ts
    entity = feed.entity.add(id="1")
    entity.trip_update.trip.trip_id = "083100_A..N"
    entity.trip_update.trip.route_id = "A"
    for stop_id, offset in [("A40N", -300), ("A32N", 120), ("A27N", 360)]:
        stu = entity.trip_update.stop_time_update.add()
        stu.stop_id = stop_id
        stu.arrival.time = now_ts + offset
    # A vehicle-only entity the parser should skip
    feed.entity.add(id="2").vehicle.trip.trip_id = "083100_A..N"
    return feed


ALERTS_JSON = {
    "header": {"gtfs_realtime_version": "1.0"},
    "entity": [
        {
            "id": "lmm:alert:1",
            "alert": {
                "active_period": [{"start": NOW_TS - 600, "end": NOW_TS + 3600}],
                "informed_entity": [{"agency_id": "MTASBWY", "route_id": "A"}, {"agency_id": "MTASBWY", "route_id": "C"}],
                "header_text": {
                    "translation": [
                        {"text": "A and C trains are delayed", "language": "en"},
                        {"text": "<p>A and C trains are delayed</p>", "language": "en-html"},
                        {"text": "Los trenes A y C tienen retrasos", "language": "es"},
                    ]
                },
                "description_text": {"translation": [{"text": "We're fixing a signal problem.", "language": "en"}]},
                "transit_realtime.mercury_alert": {"alert_type": "Delays"},
            },
        },
        {
            "id": "lmm:planned:2",
            "alert": {
                "active_period": [{"start": NOW_TS + 86400, "end": NOW_TS + 90000}],
                "informed_entity": [{"agency_id": "MTASBWY", "route_id": "L", "stop_id": "L08N"}],
                "header_text": {"translation": [{"text": "No L trains this weekend", "language": "en"}]},
                "transit_realtime.mercury_alert": {"alert_type": "Planned - Suspended"},
            },
        },
    ],
}

EQUIPMENT_JSON = [
    {
        "station": "42 St-Port Authority Bus Terminal",
        "equipmentno": "EL101",
        "equipmenttype": "EL",
        "serving": "Street to mezzanine",
        "ADA": "Y",
        "isactive": "Y",
        "elevatorsgtfsstopid": "A27",
    }
]

OUTAGES_JSON = [
    {
        "station": "42 St-Port Authority Bus Terminal",
        "equipment": "EL101",
        "equipmenttype": "EL",
        "serving": "Street to mezzanine",
        "ADA": "Y",
        "outagedate": "10/26/2026 08:00:00 AM",
        "estimatedreturntoservice": "10/26/2026 06:00:00 PM",
        "reason": "Repair",
        "isupcomingoutage": "N",
        "ismaintenanceoutage": "N",
    }
]


def gtfs_static_zip():
    """A tiny subway GTFS: A train A40 -> A32 -> A27 (northbound), and an R16 transfer."""
    files = {
        "routes.txt": "route_id,route_short_name,route_long_name,route_color,route_text_color,route_sort_order\n"
        "A,A,8 Avenue Express,0062CF,FFFFFF,1\nN,N,Broadway Express,FCCC0A,000000,2\n",
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station\n"
        "A40,High St,40.699,-73.990,1,\nA40N,High St,40.699,-73.990,,A40\nA40S,High St,40.699,-73.990,,A40\n"
        "A32,W 4 St,40.732,-74.000,1,\nA32N,W 4 St,40.732,-74.000,,A32\nA32S,W 4 St,40.732,-74.000,,A32\n"
        "A27,42 St-Port Authority,40.757,-73.989,1,\nA27N,42 St-Port Authority,40.757,-73.989,,A27\n"
        "A27S,42 St-Port Authority,40.757,-73.989,,A27\n"
        "R16,Times Sq-42 St,40.754,-73.986,1,\nR16N,Times Sq-42 St,40.754,-73.986,,R16\n"
        "R16S,Times Sq-42 St,40.754,-73.986,,R16\n"
        "R14,57 St-7 Av,40.764,-73.980,1,\nR14N,57 St-7 Av,40.764,-73.980,,R14\nR14S,57 St-7 Av,40.764,-73.980,,R14\n",
        "trips.txt": "route_id,service_id,trip_id,direction_id\nA,WKD,A_N_1,0\nA,WKD,A_S_1,1\nN,WKD,N_N_1,0\n",
        "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
        "A_N_1,08:00:00,08:00:00,A40N,1\nA_N_1,08:08:00,08:08:00,A32N,2\nA_N_1,08:14:00,08:14:00,A27N,3\n"
        "A_S_1,09:00:00,09:00:00,A27S,1\nA_S_1,09:06:00,09:06:00,A32S,2\nA_S_1,09:14:00,09:14:00,A40S,3\n"
        "N_N_1,08:00:00,08:00:00,R16N,1\nN_N_1,08:03:00,08:03:00,R14N,2\n",
        "transfers.txt": "from_stop_id,to_stop_id,transfer_type,min_transfer_time\n"
        "A27,R16,2,300\nR16,A27,2,300\nA27,A27,2,0\n",
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    buffer.seek(0)
    return buffer
