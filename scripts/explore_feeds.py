"""Week 1 — Explore the MTA API.

Hits every feed we plan to use and prints what comes back: size, entity counts and one
sample record each. Run it from the project root (no Django needed):

    python scripts/explore_feeds.py
    python scripts/explore_feeds.py --save samples/   # also save raw payloads for offline work
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests
from google.protobuf.json_format import MessageToDict
from google.transit import gtfs_realtime_pb2

BASE = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/"
PROTOBUF_FEEDS = {
    "subway-123456S": BASE + "nyct%2Fgtfs",
    "subway-ACE": BASE + "nyct%2Fgtfs-ace",
    "subway-BDFM": BASE + "nyct%2Fgtfs-bdfm",
    "subway-G": BASE + "nyct%2Fgtfs-g",
    "subway-JZ": BASE + "nyct%2Fgtfs-jz",
    "subway-L": BASE + "nyct%2Fgtfs-l",
    "subway-NQRW": BASE + "nyct%2Fgtfs-nqrw",
    "subway-7": BASE + "nyct%2Fgtfs-7",
    "subway-SIR": BASE + "nyct%2Fgtfs-si",
}
JSON_FEEDS = {
    "alerts-all": BASE + "camsys%2Fall-alerts.json",
    "elevator-outages-current": BASE + "nyct%2Fnyct_ene.json",
    "elevator-outages-upcoming": BASE + "nyct%2Fnyct_ene_upcoming.json",
    "elevator-equipment-list": BASE + "nyct%2Fnyct_ene_equipments.json",
}


def get(url):
    headers = {"User-Agent": "nyc-transit-live-explore/0.1"}
    if os.getenv("MTA_API_KEY"):
        headers["x-api-key"] = os.environ["MTA_API_KEY"]
    started = time.monotonic()
    response = requests.get(url, headers=headers, timeout=20)
    return response, time.monotonic() - started


def explore_protobuf(name, url, save_dir):
    response, took = get(url)
    print(f"\n== {name}  HTTP {response.status_code}  {len(response.content):,} bytes  {took:.2f}s")
    if response.status_code != 200:
        return
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(response.content)
    trips = sum(1 for e in feed.entity if e.HasField("trip_update"))
    vehicles = sum(1 for e in feed.entity if e.HasField("vehicle"))
    routes = sorted({e.trip_update.trip.route_id for e in feed.entity if e.HasField("trip_update")})
    age = int(time.time()) - feed.header.timestamp
    print(f"   entities={len(feed.entity)} trip_updates={trips} vehicles={vehicles} routes={routes} feed_age={age}s")
    sample = next((e for e in feed.entity if e.HasField("trip_update")), None)
    if sample:
        d = MessageToDict(sample)
        d["tripUpdate"]["stopTimeUpdate"] = d["tripUpdate"].get("stopTimeUpdate", [])[:2]
        print("   sample:", json.dumps(d)[:400])
    if save_dir:
        (save_dir / f"{name}.pb").write_bytes(response.content)


def explore_json(name, url, save_dir):
    response, took = get(url)
    print(f"\n== {name}  HTTP {response.status_code}  {len(response.content):,} bytes  {took:.2f}s")
    if response.status_code != 200:
        return
    data = response.json()
    items = data.get("entity", data) if isinstance(data, dict) else data
    print(f"   records={len(items) if hasattr(items, '__len__') else '?'}")
    if isinstance(items, list) and items:
        first = items[0]
        print("   keys:", sorted(first.keys()) if isinstance(first, dict) else type(first).__name__)
        print("   sample:", json.dumps(first)[:400])
    if save_dir:
        (save_dir / f"{name}.json").write_text(json.dumps(data, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", help="folder to save raw payloads into")
    args = parser.parse_args()
    save_dir = Path(args.save) if args.save else None
    if save_dir:
        save_dir.mkdir(parents=True, exist_ok=True)
    for name, url in PROTOBUF_FEEDS.items():
        try:
            explore_protobuf(name, url, save_dir)
        except Exception as exc:
            print(f"\n== {name}  FAILED: {exc}", file=sys.stderr)
    for name, url in JSON_FEEDS.items():
        try:
            explore_json(name, url, save_dir)
        except Exception as exc:
            print(f"\n== {name}  FAILED: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
