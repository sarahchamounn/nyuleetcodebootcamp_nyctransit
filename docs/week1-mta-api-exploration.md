# Week 1 — MTA API exploration

**Goal:** understand which MTA feeds give us the data each feature needs, what format the data is in, and what makes it tricky.

Run `python scripts/explore_feeds.py` to hit every feed and print a summary. Use `--save samples/` to keep raw copies for offline work.

## Feeds we use

| Feature | Feed | URL (under `https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/`) | Format |
|---|---|---|---|
| Live arrivals, map | Subway real-time, one feed per line group | `nyct%2Fgtfs` (1–7, S), `nyct%2Fgtfs-ace`, `-bdfm`, `-g`, `-jz`, `-l`, `-nqrw`, `-7`, `-si` | GTFS-realtime protobuf |
| Status dashboard, alerts | All service alerts | `camsys%2Fall-alerts.json` (also `subway-alerts`, `bus-alerts`) | GTFS-realtime alerts as JSON |
| Accessibility | Elevator/escalator outages, current and upcoming | `nyct%2Fnyct_ene.json`, `nyct%2Fnyct_ene_upcoming.json` | JSON |
| Accessibility | Elevator/escalator equipment list | `nyct%2Fnyct_ene_equipments.json` | JSON |
| Stations, routes, map lines, route planning | Static subway GTFS | `https://rrgtfsfeeds.s3.amazonaws.com/gtfs_subway.zip` | GTFS (zip of CSVs) |
| Bus arrivals (next sprint) | MTA Bus Time GTFS-realtime | `https://gtfsrt.prod.obanyc.com/tripUpdates?key=…` | GTFS-realtime protobuf, **key required** |

## What we learned

**Keys.** The subway, alert and elevator feeds currently respond without an API key. The client sends `x-api-key` anyway if `MTA_API_KEY` is set, in case that changes. Bus Time needs its own developer key, passed as `?key=`.

**Subway feeds are split by line group.** To cover the whole system we fetch nine feeds every cycle. Each response is protobuf, so we decode it with Google's `gtfs-realtime-bindings`.

**Stop IDs encode direction.** Real-time stop IDs look like `A27N` or `A27S`. The station is `A27` and the last letter is the direction (N = uptown/Bronx-bound, S = downtown/Brooklyn-bound). We split them before saving.

**Real-time IDs only make sense with static GTFS.** A live feed tells you "A train, trip X, arriving at A27N at 14:06". The station name, coordinates and stop order come from the static GTFS files (`stops.txt`, `routes.txt`, `trips.txt`, `stop_times.txt`, `transfers.txt`). That's why the static loader exists.

**Times are Unix epoch seconds (UTC).** We store everything timezone-aware and convert to New York time only when showing it.

**Alerts carry an MTA extension.** Each alert has a `transit_realtime.mercury_alert` object whose `alert_type` (for example "Delays" or "Planned - Part Suspended") is what we use to compute a line's status. Alert text comes in several languages, plus `-html` variants. That helps our multilingual feature.

**Elevator data comes in two parts.** Outage records have the equipment number and station name but not always a GTFS stop ID. The equipment list maps equipment numbers to GTFS stop IDs. We join the two so outages attach to the right station.

**Freshness.** Feeds update roughly every 30 seconds. Polling every user request would be slow and wasteful, so a background poller refreshes the data and the API reads from our database.

## Open questions
- How long are feeds unavailable during MTA outages? (`/api/health` will tell us over time.)
- Do we need vehicle positions for the map, or are arrivals at stations enough?
