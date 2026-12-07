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
- **Reminders that work while the app is closed:**
  - **Night check-in** (9 pm by default): "Going to College tomorrow? Leave by 8:15 to pay about ₹106." Answer **Yes** or **Skip tomorrow** right from the notification.
  - **Morning alert** a few minutes before your leave-by time. LeaveBy pre-loads fresh fares first, then sends "Leave by 8:15. Meter auto ₹106, 4 min away" with a **Book ₹106** button that books without opening the app.
  - **Price logging** every 5 minutes around your usual time on commute days, so the forecast learns your route on its own.
  - **Plan tomorrow:** a different time just once, or a day off.

> **Development status:** ride providers are still **mocks** with illustrative fares. Bookings are marked as practice bookings, and no auto is ordered.

## Screens

| Today | Book | Routines | Spend | Set up |
|:-:|:-:|:-:|:-:|:-:|
| ![Today](docs/screenshots/today.png) | ![Booking](docs/screenshots/booked.png) | ![Routines](docs/screenshots/routines.png) | ![Rides](docs/screenshots/rides.png) | ![Setup](docs/screenshots/setup.png) |

The design is built around the Bengaluru auto-rickshaw: its green body, its yellow hood, and the fare meter's red seven-segment digits (the open-source [DSEG](https://github.com/keshikan/DSEG) font).

## Tech stack

**Backend:** FastAPI, SQLAlchemy 2, Alembic, MySQL 8, Celery + Redis + Beat, Web Push (VAPID), Docker Compose, pytest
**Frontend:** React 19, TypeScript, Vite, React Router, as an installable web app

## Getting started

**Backend** (needs Docker Desktop)

```bash
cp .env.example .env        # then change the passwords
docker compose run --rm api python -m app.scripts.make_vapid_keys   # paste the two lines into .env
docker compose up --build   # MySQL, Redis, API (http://localhost:8000/docs), Celery worker and Beat
```

**Frontend**

```bash
cd frontend
npm install
npm run dev                 # http://localhost:5173
```

Sign in with any 10-digit number. A new number creates an account, then you set up your daily ride. Turn on reminders under **Routines**.

Browsers only allow notifications on HTTPS or localhost, so to get reminders on your phone, deploy LeaveBy or use a tunnel such as ngrok. On iPhone, add it to the Home Screen first.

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
| `GET/PATCH /me/reminders` | Check-in time and how early the morning alert comes |
| `GET /push/public-key`, `POST/DELETE /push/subscriptions`, `POST /push/test` | Web Push setup |
| `GET /checkins?day=`, `PUT /checkins/{routine}/{day}` | Going, skipping, or a different time for one day |
| `POST /notifications/action` | Notification buttons (one-time token, no login) |

## Running tests

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q                   # 39 tests
```

## Project structure

```
backend/
  app/
    routers/     API endpoints
    services/    business logic: quotes, forecast, bookings, reminders, push
    worker.py    Celery app and the once-a-minute tick
    providers/   ride provider adapters (mock now, Namma Yatri planned)
    models.py    database tables
    schemas.py   request and response shapes
  alembic/       database migrations (0001 tables, 0002 bookings, 0003 reminders)
  tests/
frontend/
  src/
    screens/     Welcome, Setup, Today, Routines (+ reminders), Rides, CheckIn
  public/sw.js   service worker: shows reminders, handles their buttons
    components.tsx, api.ts, format.ts, state.tsx, styles.css
docker-compose.yml
```

See [WALKTHROUGH.md](WALKTHROUGH.md) for a detailed explanation of how the code works.

## Roadmap

- Real auth: phone OTP and JWT, replacing the `X-User-Id` dev header
- A native Android app for alarm-style morning alerts (web notifications can't ring through silent mode)
- A real Namma Yatri / Beckn adapter for live fares and booking
- Trip sharing with a trusted contact
