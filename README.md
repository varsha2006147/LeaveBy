# LeaveBy

**Know when to leave. Pay less for your daily auto.**

LeaveBy is a commute assistant for daily auto riders. It learns your regular
trips, compares fares across ride providers, and logs every price it sees, so
it can tell you the best time to leave and book your usual ride in one tap.

It started from a real problem: leaving just 5 minutes late on a daily commute
often means paying more, and there's no time in the morning to check every app.

## Features

**Available now (stage 1)**
- Save places (Home, College) and recurring routines (e.g. weekdays at 8:15)
- Compare fares across providers, cheapest first
- Every quote is logged with a timestamp, building a price history per route
- Provider adapter design, so new ride sources plug in without touching the core

**Planned**
- Night-before check-in and morning pre-fetch of quotes
- One-tap booking via the open ONDC / Beckn network (Namma Yatri)
- "Leave by 8:10 to save ₹35" suggestions from your own price history
- Monthly commute spend summary
- Trip sharing with a trusted contact and alerts if a ride doesn't start
- Installable PWA with push notifications

## Tech stack

FastAPI · SQLAlchemy 2 · Alembic · MySQL 8 · Docker Compose · pytest
(planned: Redis, Celery, React PWA, Web Push)

## Getting started

Requires Docker Desktop.

```bash
cp .env.example .env        # then change the passwords
docker compose up --build
```

API docs: http://localhost:8000/docs

### Try it

1. `POST /users` with `{"name": "Varsha", "phone": "9876543210"}` and note the `id`.
2. Send the header `X-User-Id: <id>` on all other requests. This is temporary dev
   auth and will be replaced by phone OTP + JWT.
3. `POST /places` twice, for Home and College.
4. `POST /routines` with both place ids, a `departure_time` like `"08:15"`, and
   `days` like `["mon","tue","wed","thu","fri"]`.
5. `POST /routines/{id}/quotes` to compare fares.
6. `GET /routines/{id}/quotes/history` to see logged prices.

## Running tests

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
```

## Project structure

```
backend/
  app/
    routers/     API endpoints
    services/    business logic
    providers/   ride provider adapters (mock now, Namma Yatri planned)
    models.py    database tables
    schemas.py   request and response shapes
  alembic/       database migrations
  tests/
docker-compose.yml
```

## Status

Early development. Fares currently come from mock providers with illustrative
pricing, not real tariffs.

See [WALKTHROUGH.md](WALKTHROUGH.md) for a detailed explanation of how the
code works.
