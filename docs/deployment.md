# Week 8 — Deployment

The app is one Django project that serves both the API (`/api/...`) and the frontend (`/`).
In production it runs as **two processes from the same code**:

| Process | Command | Job |
|---|---|---|
| web | `gunicorn config.wsgi:application` | API + frontend (static files served by WhiteNoise) |
| worker | `python manage.py poll_feeds` | Refreshes MTA data every 30 s |

Both share one PostgreSQL database.

## Option A — Render (recommended, uses `render.yaml`)

1. Push the repo to GitHub.
2. In Render: **New → Blueprint**, pick the repo. Render reads `render.yaml` and creates the database, the web service and the poller.
3. Fill in the secret values it asks for (Bus Time key, Firebase values — see below).
4. After the first deploy, open the web service's **Shell** and run once:
   ```bash
   python manage.py load_gtfs_static
   ```
5. Open `https://<your-service>.onrender.com/api/health` — every feed should show `"ok": true` within a minute.

Notes: Render's free web services sleep after inactivity (first load takes ~30 s). Background workers are not free on Render, so the poller uses the cheapest paid plan. If that's a problem, run the poller from a scheduled job (`poll_feeds --once` every minute) instead.

## Option B — Docker Compose (any VM, or a laptop for the demo)

```bash
cp .env.example .env          # set DJANGO_SECRET_KEY and DJANGO_DEBUG=False
docker compose up --build -d
docker compose run --rm web python manage.py load_gtfs_static
```
App at http://localhost:8000.

## Option C — Heroku / Railway style (uses `Procfile`)

Create a PostgreSQL add-on (it sets `DATABASE_URL`), set the environment variables below, then scale `web=1 worker=1`.

## Environment variables in production

| Variable | Value |
|---|---|
| `DJANGO_DEBUG` | `False` |
| `DJANGO_SECRET_KEY` | long random string (the app refuses to start without one) |
| `DJANGO_ALLOWED_HOSTS` | your domain, e.g. `.onrender.com` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://your-domain` |
| `DATABASE_URL` | set by the host |
| `MTA_BUS_TIME_KEY` | from https://register.developer.obanyc.com/ (optional: buses stay off without it) |
| `FIREBASE_CREDENTIALS_JSON` | service-account JSON, pasted as one line (server verifies sign-ins) |
| `FIREBASE_WEB_API_KEY`, `FIREBASE_WEB_AUTH_DOMAIN`, `FIREBASE_WEB_PROJECT_ID`, `FIREBASE_WEB_APP_ID` | public web config (browser signs in) |

### Firebase setup checklist
1. Firebase console → **Authentication → Sign-in method** → enable **Google**.
2. **Authentication → Settings → Authorized domains** → add your production domain.
3. **Project settings → Your apps** → add a Web app → copy the four `FIREBASE_WEB_*` values.
4. **Project settings → Service accounts** → generate a private key → paste it into `FIREBASE_CREDENTIALS_JSON`.

With `DJANGO_DEBUG=False` and no Firebase values, the app still works; only sign-in (and therefore favorites and personal alerts) is hidden.

## Before the final demo

- `python manage.py test transit` passes.
- `/api/health` shows every feed fresh.
- Keep `python manage.py seed_demo --loop` ready on a laptop as a backup if the network or the MTA is down (see README).
