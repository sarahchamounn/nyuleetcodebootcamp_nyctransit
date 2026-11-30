# API reference

Base URL in development: `http://127.0.0.1:8000/api/`. Every response is JSON.

| Method | Path | What it returns |
|---|---|---|
| GET | `/health` | Each feed's last successful refresh and any error |
| GET | `/status` | Service Status Dashboard: one status per subway line (cached 15 s) |
| GET | `/routes` | All routes, with colors |
| GET | `/routes/<route_id>/stops?direction=N` | Ordered stations on a route (for map lines) |
| GET | `/stations?q=times` | Station search by name or stop ID |
| GET | `/stations/nearby?lat=40.75&lon=-73.98&limit=5` | Closest stations with distance in metres and the lines serving them |
| GET | `/map` | Every subway line with its ordered stations, all station coordinates, and stations with an elevator/escalator out (one call for the whole map) |
| GET | `/arrivals?stop=A27&limit=8` | Next trains at a station, split northbound and southbound, the lines serving it, plus the elevator outage count |
| GET | `/bus/arrivals?stop=401921` | Next buses at a Bus Time stop code, grouped by route (needs `MTA_BUS_TIME_KEY`) |
| GET | `/alerts?route=A&mode=subway&lang=es&active=true` | Service alerts, filterable, with text in the requested language when available |
| GET | `/accessibility?stop=A27&include_upcoming=true&ada_only=true` | Elevator and escalator outages |
| GET | `/route?from=A40&to=R14` | Up to 3 route options (direct or one transfer), with the next departure |
| GET / PATCH | `/me` | 🔒 Profile; PATCH `{"preferred_language":"es"}` (en, es, zh, ru, ko, ht) |
| GET / POST | `/me/favorites` | 🔒 List favorites, or add one with `{"station":"A27"}` or `{"route":"A"}` |
| DELETE | `/me/favorites/<id>` | 🔒 Remove a favorite |
| GET | `/me/alerts` | 🔒 Active alerts that affect the user's favorites, in their preferred language (the frontend polls this for notifications) |

Outside `/api/`: `GET /` serves the web app and `GET /config.js` gives it its runtime settings (public Firebase web config, whether dev sign-in and buses are enabled).

🔒 = send `Authorization: Bearer <Firebase ID token>`. In local dev without Firebase, use `Bearer dev:<any-name>`.

## Examples

```bash
curl "http://127.0.0.1:8000/api/arrivals?stop=A27"
```
```json
{
  "station": {"stop_id": "A27", "name": "42 St-Port Authority Bus Terminal", "lat": 40.757, "lon": -73.989},
  "northbound": [{"route_id": "A", "trip_id": "…", "arrival_time": "2026-10-26T14:04:00+00:00", "minutes_away": 3}],
  "southbound": [{"route_id": "C", "trip_id": "…", "arrival_time": "2026-10-26T14:06:30+00:00", "minutes_away": 5}],
  "data_as_of": "2026-10-26T14:00:41+00:00",
  "elevator_outages": 1
}
```

```bash
curl "http://127.0.0.1:8000/api/route?from=A40&to=R14"
```
```json
{
  "from": "High St", "to": "57 St-7 Av",
  "options": [{
    "legs": [
      {"route_id": "A", "direction": "N", "from_station": "A40", "to_station": "A27", "stops": 6, "from_name": "High St", "to_name": "42 St-Port Authority Bus Terminal"},
      {"route_id": "N", "direction": "N", "from_station": "R16", "to_station": "R14", "stops": 1, "from_name": "Times Sq-42 St", "to_name": "57 St-7 Av"}
    ],
    "transfers": 1, "score": 11, "next_departure": "2026-10-26T14:03:10+00:00"
  }]
}
```

```bash
curl -X POST "http://127.0.0.1:8000/api/me/favorites" \
  -H "Authorization: Bearer dev:sarah" -H "Content-Type: application/json" \
  -d '{"station": "A27"}'
```
