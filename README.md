# NYC Transit Live

Real-time NYC subway status, arrivals, trip planning, accessibility info and alerts — in one web app, built on MTA open data.

**Final version (Week 9).** One Django project serves the JSON API and the web frontend.

## Features

| Feature | Where in the app | Backed by |
|---|---|---|
| Service status dashboard (every line, auto-refresh 30 s) | Status | `GET /api/status`, `/api/alerts` |
| Interactive subway map, lines on/off, "stations near me" | Map | `GET /api/map`, `/api/stations/nearby` |
| Live arrivals by direction, per station | Stations | `GET /api/arrivals` |
| Trip planner (direct or one transfer) with next train and warnings | Trip planner | `GET /api/route` |
| Elevator & escalator outages, current and planned, ADA filter | Accessibility, station pages, map | `GET /api/accessibility` |
| Bus arrivals by stop code | Bus | `GET /api/bus/arrivals` (needs a Bus Time key) |
| Sign-in with Google (Firebase), saved stations and lines | My trips | `/api/me/favorites` |
| Delay alerts for saved lines: in-app + browser notifications | Bell icon, My trips | `GET /api/me/alerts` |
| English / Español / 中文 interface; MTA alert text in the chosen language | Language menu | `?lang=` on alert endpoints |

## Architecture

```
MTA feeds ──► poll_feeds (every 30 s) ──► parsers ──► PostgreSQL ──► REST API ──► frontend (same origin)
  subway GTFS-RT, Bus Time GTFS-RT,         protobuf/JSON  snapshot     /api/...     status, map, stations,
  alerts JSON, elevator/escalator JSON      → plain dicts  tables                    trip planner, my trips
static GTFS zip ──► load_gtfs_static (once) ──► stations, routes, stop order, transfers
Firebase Auth (Google sign-in in the browser) ──► ID token ──► /api/me/* verifies it with firebase-admin
```

The browser never calls the MTA. The poller handles fetching, errors and keys in one place, and the API answers from our own database, so responses are fast and the MTA is not hit once per user.

## Run it locally

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # defaults work for local dev (SQLite, no keys)

python manage.py migrate
python manage.py load_gtfs_static  # stations, routes, stop order (~1 min)
```

Then in two terminals:

```bash
python manage.py poll_feeds        # terminal 1: refreshes live data every 30 s
python manage.py runserver         # terminal 2: app at http://127.0.0.1:8000/
```

In local dev without Firebase, **Sign in** asks for any name (it sends a `dev:<name>` token that the backend accepts only when `DJANGO_DEBUG=True`).

### Offline demo mode (backup for the live demo)

No internet, or the MTA feeds are down? Use a fresh database and load the built-in demo data instead of `load_gtfs_static` + `poll_feeds`:

```bash
python manage.py migrate
python manage.py seed_demo --loop   # 7 lines, ~50 stations, alerts, outages; arrivals refresh every 30 s
python manage.py runserver
```

The demo data uses real stop IDs and approximate coordinates, with made-up alerts and outages. It is clearly not the full network — use it only as a fallback.

### Tests

```bash
python manage.py test transit       # 36 tests, all offline
```

They cover feed parsing (subway, bus, alerts, elevators), the poller's error handling, every API endpoint, sign-in rules, favorites, personal alerts, the frontend shell and the demo seed.

## Deploy

See [`docs/deployment.md`](docs/deployment.md). Short version: `render.yaml` deploys web + poller + PostgreSQL on Render; `docker-compose.yml` runs the same stack anywhere; `Procfile` covers Heroku-style hosts.

## Auth (Firebase)

- **Browser:** the frontend loads the Firebase JS SDK only when `FIREBASE_WEB_*` values are set, signs the user in with Google, and sends `Authorization: Bearer <ID token>` to `/api/me/*`.
- **Server:** set `FIREBASE_CREDENTIALS_FILE` (path) or `FIREBASE_CREDENTIALS_JSON` (the key itself) so `firebase-admin` can verify tokens. Keys never go in git.

## Project layout

```
config/                     Django settings and root URLs
frontend/                   The web app (no build step): index.html, css/, js/, vendor/leaflet
  js/app.js                 router, language switch, sign-in button, alert notifications
  js/views.js               status, stations, trip planner, accessibility, bus, my trips
  js/map.js                 Leaflet subway map
  js/api.js, auth.js        API client, Firebase / dev sign-in
  js/i18n.js                interface text in English, Spanish and Chinese
transit/
  models.py                 database schema
  mta/feeds.py              every MTA URL
  mta/client.py             HTTP + protobuf decoding
  mta/parsers.py            raw feed → plain dicts (pure, tested)
  services/ingest.py        save parsed data, track feed health
  services/status.py        alerts → per-line status
  services/route_planner.py direct / one-transfer trip search
  views.py, urls.py         JSON API
  web.py                    serves the frontend and /config.js
  auth.py                   Firebase token check
  management/commands/      load_gtfs_static, poll_feeds, seed_demo
  tests/                    offline tests + sample payloads
scripts/explore_feeds.py    Week 1 feed explorer
docs/                       feed exploration, schema, API reference, deployment
Dockerfile, docker-compose.yml, render.yaml, Procfile   deployment
```

## By week

| Week | Task | Where |
|---|---|---|
| 1 | Explore MTA API | `docs/week1-mta-api-exploration.md`, `scripts/explore_feeds.py` |
| 2 | Dev environment, schema, backend framework | `requirements.txt`, `.env.example`, `transit/models.py`, `docs/database-schema.md` |
| 3 | Live transit updates backend | `poll_feeds`, `services/ingest.py`, `mta/parsers.py`, `views.py` |
| 4 | Mid-checkpoint: route planning | `services/route_planner.py`, `GET /api/route` |
| 5–6 | Frontend, Firebase, map, dashboard, favorites | `frontend/`, `auth.py`, `/api/map`, `/api/me/*` |
| 7 | Accessibility view, alerts & notifications, multilingual, bus arrivals, testing | `frontend/js/views.js`, `i18n.js`, `/api/bus/arrivals`, `tests/test_final.py` |
| 8 | Deployment | `Dockerfile`, `docker-compose.yml`, `render.yaml`, `docs/deployment.md` |
| 9 | Final presentation | offline demo mode: `seed_demo --loop` |

## Known limits

- Trip planning covers up to one transfer and ranks by stops, not live travel time.
- Station complexes with several GTFS IDs (e.g. Times Sq: `127`, `R16`, `725`) show as separate stations; the planner links them through transfers.
- Browser notifications work while the app is open in a tab (no push service worker yet).
- Bus arrivals need a free MTA Bus Time key and the stop code from the sign.
