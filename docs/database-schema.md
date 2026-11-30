# Week 2 — Database schema

The models live in `transit/models.py`. There are three groups of tables.

```mermaid
erDiagram
    Route ||--o{ RouteStop : "has ordered stops"
    Station ||--o{ RouteStop : "served by"
    Station ||--o{ Transfer : "walk to"
    Station ||--o{ Equipment : "has"
    Equipment ||--o{ EquipmentOutage : "can be out"
    Station ||--o{ EquipmentOutage : "affects"
    UserProfile ||--o{ Favorite : "saves"
    Station ||--o{ Favorite : "favorited"
    Route ||--o{ Favorite : "favorited"

    Route { string route_id PK  string mode  string short_name  string long_name  string color }
    Station { string stop_id PK  string name  float lat  float lon }
    RouteStop { int id PK  string route_id FK  string station_id FK  char direction  int sequence }
    Transfer { int id PK  string from_station FK  string to_station FK  int min_transfer_seconds }
    Arrival { int id PK  string feed  string route_id  string trip_id  string station_id  char direction  datetime arrival_time  datetime fetched_at }
    ServiceAlert { string alert_id PK  string mode  string alert_type  text header  json translations  json route_ids  json stop_ids  datetime active_start  datetime active_end  bool is_active }
    Equipment { string equipment_id PK  char equipment_type  string station_name  bool ada  json gtfs_stop_ids  string station_id FK }
    EquipmentOutage { int id PK  string equipment_code  string station_id FK  string reason  datetime outage_start  datetime estimated_return  bool is_upcoming }
    FeedStatus { string name PK  datetime last_success  bool ok  int entity_count  text error }
    UserProfile { int id PK  string firebase_uid UK  string email  string preferred_language }
    Favorite { int id PK  int user_id FK  string station_id FK  string route_id FK  bool notify_on_alerts }
```

## Static reference data (loaded once from static GTFS)
- **Route**: one row per subway line, with its official color for the map.
- **Station**: parent stations only (for example `A27`), not the N/S platforms.
- **RouteStop**: the ordered stations of each route in each direction. It's built from the route's longest scheduled trip. It drives the map lines and route planning.
- **Transfer**: walking connections between different station IDs, such as 42 St-Port Authority ↔ Times Sq-42 St.

## Live snapshots (refreshed by the poller)
- **Arrival**: predicted arrivals. Each poll replaces one feed's rows. `route_id` and `station_id` are plain strings rather than foreign keys, so live data still saves if static data is missing or out of date.
- **ServiceAlert**: upserted by alert ID. Alerts that disappear from the feed are deleted. `translations` holds the header in every language the MTA provides.
- **Equipment / EquipmentOutage**: all elevators and escalators, plus the ones currently or soon out of service, linked to a Station when we can match the GTFS stop ID.
- **FeedStatus**: when each feed last succeeded. It's exposed at `/api/health`.

## User data
- **UserProfile**: one row per Firebase user, keyed by `firebase_uid`. Passwords never touch our database; Firebase handles them.
- **Favorite**: a saved station or route. A database constraint enforces exactly one of the two, with no duplicates per user.

## Design decisions
- **Snapshot tables instead of history.** We only need "now" for this app, which keeps tables small. Storing history would be a separate table if we later want delay analytics.
- **JSON fields for alert routes and stops.** An alert can touch many lines, and we always read the whole alert, so a JSON list is simpler than a join table.
- **SQLite locally, PostgreSQL in deployment.** Switching is done in `.env`, with no code changes.
