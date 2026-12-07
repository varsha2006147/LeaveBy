<div align="center">

# LeaveBy

**Know the minute to leave. Pay less for your daily auto.**

[![CI](https://github.com/varsha2006147/LeaveBy/actions/workflows/ci.yml/badge.svg)](https://github.com/varsha2006147/LeaveBy/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

![LeaveBy screens: welcome, today's leave-by meter, booking, routines and spend](docs/screenshots/hero.png)

</div>

LeaveBy is a commute assistant for daily auto riders in Bengaluru. It learns your regular trip, logs every fare it sees, and each morning tells you **the minute to leave** so your auto costs least. Then you book in one tap.

It started from a real problem: leaving five minutes late on a daily commute often means paying more, and there's no time in the morning to check every app.

## What it does

- **Leave-by forecast.** For every 5 minutes from half an hour before your usual time to half an hour after, LeaveBy estimates the cheapest auto fare. It uses your own logged fares for this route when it has at least three at that time of day, and current provider prices otherwise. It only tells you to leave early if that saves at least ₹5, and then picks the *latest* time that does. Leaving 25 minutes early to save ₹2 isn't advice.
- **Fare by when you leave.** A strip of bars shows exactly what leaving late costs.
- **Compare rides now.** Prices from every provider, cheapest first. Every check is logged, so the forecast gets sharper the more you use it.
- **One-tap booking** for providers that support it, with a 10-minute freshness limit on fares and no double-booking.
- **Spend this month.** Rides, spend, and money saved, where "saved" is honest: it compares each booking with the next-cheapest auto at the moment you booked.
- **Routines.** Change the time, days, or pause a commute.

> **Development status:** ride providers are still **mocks** with illustrative fares. Bookings are marked as practice bookings, and no auto is ordered.

## Screens

| Today | Book | Routines | Spend | Set up |
|:-:|:-:|:-:|:-:|:-:|
| ![Today](docs/screenshots/today.png) | ![Booking](docs/screenshots/booked.png) | ![Routines](docs/screenshots/routines.png) | ![Rides](docs/screenshots/rides.png) | ![Setup](docs/screenshots/setup.png) |

The design is built around the Bengaluru auto-rickshaw: its green body, its yellow hood, and the fare meter's red seven-segment digits (the open-source [DSEG](https://github.com/keshikan/DSEG) font).

## Tech stack

**Backend:** FastAPI, SQLAlchemy 2, Alembic, MySQL 8, Docker Compose, pytest
**Frontend:** React 19, TypeScript, Vite, React Router, as an installable web app

## Getting started

**Backend** (needs Docker Desktop)

```bash
cp .env.example .env        # then change the passwords
docker compose up --build   # API on http://localhost:8000, docs at /docs
```

**Frontend**

```bash
cd frontend
npm install
npm run dev                 # http://localhost:5173
```

Sign in with any 10-digit number. A new number creates an account, then you set up your daily ride.

## API

| Endpoint | Does |
|---|---|
| `POST /users`, `POST /users/session` | Sign up, and the dev-only sign-in by phone |
| `GET/POST/PATCH/DELETE /places` | Saved places, with ownership checks |
| `GET /places/search?q=` | Place search (OpenStreetMap, proxied) |
| `GET/POST/PATCH/DELETE /routines` | Daily commutes |
| `POST /routines/{id}/quotes` | Compare fares now (logged) |
| `GET /routines/{id}/forecast?day=` | Leave-by forecast for a day |
| `GET /routines/{id}/quotes/history` | Logged prices |
| `POST /quotes/{id}/book` | Book a fresh, bookable quote |
| `GET /bookings`, `GET /bookings/summary` | Ride history and this month's spend |

## Running tests

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q                   # 27 tests
```

## Project structure

```
backend/
  app/
    routers/     API endpoints
    services/    business logic: quotes, forecast, bookings
    providers/   ride provider adapters (mock now, Namma Yatri planned)
    models.py    database tables
    schemas.py   request and response shapes
  alembic/       database migrations (0001 tables, 0002 bookings)
  tests/
frontend/
  src/
    screens/     Welcome, Setup, Today, Routines, Rides
    components.tsx, api.ts, format.ts, state.tsx, styles.css
docker-compose.yml
```

See [WALKTHROUGH.md](WALKTHROUGH.md) for a detailed explanation of how the code works.

## Roadmap

- Real auth: phone OTP and JWT, replacing the `X-User-Id` dev header
- Scheduled price logging and a night-before check-in (Redis, Celery, Beat)
- Push notifications: "Leave in 10 minutes. Your auto is ₹96 right now."
- A real Namma Yatri / Beckn adapter for live fares and booking
- Trip sharing with a trusted contact
