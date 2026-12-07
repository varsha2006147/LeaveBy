<div align="center">

# LeaveBy

**Know the minute to leave. Pay less for your daily auto.**

A commute assistant for daily auto riders in Bengaluru. It learns your regular trip, watches fares around your usual time, tells you the cheapest minute to leave, and lets you book from the notification.

[![CI](https://github.com/varsha2006147/LeaveBy/actions/workflows/ci.yml/badge.svg)](https://github.com/varsha2006147/LeaveBy/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-37814A?logo=celery&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

![LeaveBy screens: welcome, the leave-by meter, a booking, routines and monthly spend](docs/screenshots/hero.png)

</div>

---

## Contents

- [Why LeaveBy](#why-leaveby)
- [A day with LeaveBy](#a-day-with-leaveby)
- [Features](#features)
- [Screens](#screens)
- [How it works](#how-it-works)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [API](#api)
- [Testing](#testing)
- [Project structure](#project-structure)
- [Security notes](#security-notes)
- [Limitations](#limitations)
- [Roadmap](#roadmap)

---

## Why LeaveBy

Leaving five minutes late on a daily auto commute often means paying more. Morning surge climbs, and meter autos ask for a "little extra" at peak. But nobody has time at 8 am to check three apps.

LeaveBy does that checking for you, every day, and turns it into a single line: **leave by 8:15, pay ₹106.**

> **Development status:** ride providers are **mocks** with illustrative fares, built to behave like a real meter app and a real ride-hailing app. Bookings are labelled as practice bookings, and no auto is ordered. A real Namma Yatri / Beckn adapter is next on the roadmap.

## A day with LeaveBy

| When | What happens |
|---|---|
| **9:00 pm** | 🔔 *"Going to College tomorrow? Leave by 8:15 to pay about ₹106 (₹16 less than 8:40)."* Tap **Yes** or **Skip tomorrow** right from the notification. |
| **8:10 to 9:10 am** | Every 5 minutes, LeaveBy quietly logs fares for your route, so tomorrow's forecast is based on *your* real prices. |
| **8:05 am** | Fresh fares are loaded, then 🔔 *"Leave by 8:15. Meter auto to College is ₹106, 4 min away."* It stays on screen and vibrates. Tap **Book ₹106**. |
| **8:05 am** | 🔔 *"Auto booked. Reference DEMO-820EEC."* The app was never opened. |
| **Any time** | Open LeaveBy to see the fare meter, compare rides, change tomorrow's time, or see this month's spend. |

## Features

### Leave-by forecast
- For every 5 minutes, from half an hour before your usual time to half an hour after, LeaveBy estimates the cheapest auto fare.
- It uses **your own logged fares** when it has at least three at that time of day (median, so one odd surge doesn't skew it), and live provider prices otherwise.
- It suggests leaving early only if that saves **at least ₹5**, and then picks the **latest** time that does. Leaving 25 minutes early to save ₹2 isn't advice.

### Reminders that work while the app is closed
- **Night check-in** at a time you choose, with **Yes** and **Skip tomorrow** buttons.
- **Morning alert** 5 to 20 minutes before your leave-by time. It pre-loads fresh fares, then offers **Book ₹X**.
- **Plan tomorrow:** go at a different time just once, or take a day off.
- **Price logging** every 5 minutes around your departure on commute days.

### Rides
- **Compare now:** every provider, cheapest first. Every check is logged.
- **One-tap booking**, with a 10-minute freshness limit on fares and no double-booking.
- **Monthly spend:** rides, total, average fare, and honest savings. Each booking is compared with the *next-cheapest auto at the moment you booked*, never with a made-up "normal price".

### Routines
Several commutes (college, office, gym), each with its own time and days. Pause one without deleting it.

## Screens

| Today | Booking | Reminders | Plan tomorrow |
|:-:|:-:|:-:|:-:|
| ![Today: the leave-by meter and fare-by-departure strip](docs/screenshots/today.png) | ![A confirmed booking](docs/screenshots/booked.png) | ![Reminder settings](docs/screenshots/reminders.png) | ![Going, skipping, or changing tomorrow's time](docs/screenshots/plan-tomorrow.png) |
| **Welcome** | **Routines** | **Spend** | **Set up** |
| ![Welcome](docs/screenshots/welcome.png) | ![Routines](docs/screenshots/routines.png) | ![Monthly spend](docs/screenshots/rides.png) | ![First-run setup](docs/screenshots/setup.png) |

**Design:** the Bengaluru auto-rickshaw. Auto green, hood yellow, and a fare meter whose seven-segment digits use the open-source [DSEG](https://github.com/keshikan/DSEG) font. It's a light morning interface, with the meter as its one loud element.

## How it works

### Architecture

```mermaid
flowchart LR
    subgraph Phone["Phone / browser"]
        UI["React app<br/>(Vite, TypeScript)"]
        SW["Service worker<br/>sw.js"]
    end

    subgraph Server["Docker Compose"]
        API["FastAPI"]
        DB[("MySQL")]
        R[("Redis")]
        Beat["Celery Beat<br/>every minute"]
        W["Celery worker<br/>run_tick()"]
    end

    Prov["Ride providers<br/>(mock adapters)"]
    Push["Web Push service<br/>(Google / Mozilla / Apple)"]

    UI -- REST --> API
    API --> DB
    API --> Prov
    Beat -- "tick" --> R --> W
    W --> DB
    W --> Prov
    W -- "VAPID-signed push" --> Push --> SW
    SW -- "button tap: one-time token" --> API
```

### The forecast

`backend/app/services/forecast.py`

```
for each 5-minute slot from (usual − 30 min) to (usual + 30 min):
    if ≥ 3 of your logged fares fall within ±2.5 min of that time (last 28 days):
        price = median of the cheapest auto at each of those fetches      → source "history"
    else:
        price = cheapest auto the providers quote for that time today      → source "estimate"

leave_by = latest slot ≤ usual time whose price is within ₹5 of the cheapest
if usual price − leave_by price < ₹5: leave_by = usual time
```

### The reminder tick

`backend/app/services/reminders.py`. Celery Beat runs it once a minute.

```mermaid
sequenceDiagram
    participant Beat
    participant Worker
    participant DB as MySQL
    participant Push as Push service
    participant Phone as Service worker
    participant API

    Beat->>Worker: tick (21:00)
    Worker->>DB: create tomorrow's CheckIn, plan leave-by
    Worker->>Push: "Going to College tomorrow?" + one-time token
    Push->>Phone: show notification [Yes] [Skip]
    Phone->>API: POST /notifications/action {token, "going"}
    API->>DB: CheckIn = going, token cleared

    Beat->>Worker: tick (08:05 next day)
    Worker->>DB: log fresh quotes (pre-load)
    Worker->>Push: "Leave by 8:15. ₹106" + booking token
    Push->>Phone: show notification [Book ₹106]
    Phone->>API: POST /notifications/action {token, "book"}
    API->>DB: Booking created
```

Each step records what it did on the day's `CheckIn` row. So a step runs **exactly once** even though the tick repeats every minute, and a missed tick just catches up on the next one.

## Getting started

### With Docker (recommended)

Needs Docker Desktop.

```bash
git clone https://github.com/varsha2006147/LeaveBy.git && cd LeaveBy
cp .env.example .env                                                # then change the passwords
docker compose run --rm api python -m app.scripts.make_vapid_keys  # paste the two lines into .env
docker compose up --build
```

This starts five services: **mysql**, **redis**, **api** (http://localhost:8000, interactive docs at `/docs`), **worker** and **beat**.

Then start the web app:

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Sign in with any 10-digit number. A new number creates an account, and the app walks you through setting up your daily ride. Turn on reminders under **Routines**, then **Send a test reminder**.

### Without Docker

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export DATABASE_URL=sqlite:///./leaveby.db REDIS_URL=redis://localhost:6379/0   # plus the VAPID keys
alembic upgrade head
uvicorn app.main:app --reload                 # terminal 1
celery -A app.worker worker --loglevel=info   # terminal 2 (needs a local Redis)
celery -A app.worker beat --loglevel=info     # terminal 3
```

### Reminders on your phone

Browsers only allow notifications on **HTTPS** (or localhost). To try reminders on a phone, deploy LeaveBy or expose the API and web app through a tunnel such as `ngrok`, and set `PUBLIC_API_URL`, `CORS_ORIGINS` and `VITE_API_URL` to the public addresses. On iPhone (iOS 16.4+), add LeaveBy to the Home Screen and open it from there.

## Configuration

Backend settings are environment variables, read by `backend/app/config.py`. In Docker they come from `.env`.

| Variable | Default | What it's for |
|---|---|---|
| `DATABASE_URL` | MySQL in Docker | SQLAlchemy URL. `sqlite:///./leaveby.db` works for quick local runs. |
| `REDIS_URL` | `redis://redis:6379/0` | Celery's message broker |
| `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` | *(empty)* | Web Push keys. Generate with `python -m app.scripts.make_vapid_keys`. **Never commit the private key.** |
| `VAPID_SUBJECT` | `mailto:leaveby@example.com` | Contact address push services can reach |
| `PUBLIC_API_URL` | `http://localhost:8000` | Where notification buttons call the API from the phone |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated web app origins allowed to call the API |
| `NOMINATIM_URL` | OpenStreetMap | Place search backend |

Frontend: `VITE_API_URL` (default `http://localhost:8000`). See `frontend/.env.example`.

## API

Interactive docs at **`/docs`** when the API is running. Every endpoint except sign-up, sign-in, the push public key and notification actions needs the `X-User-Id` header (see [Security notes](#security-notes)).

| Area | Endpoint | Does |
|---|---|---|
| Account | `POST /users` | Sign up |
| | `POST /users/session` | Dev-only sign-in by phone |
| Places | `GET/POST/PATCH/DELETE /places` | Saved places |
| | `GET /places/search?q=` | Place search (OpenStreetMap, proxied) |
| Routines | `GET/POST/PATCH/DELETE /routines` | Daily commutes |
| Fares | `POST /routines/{id}/quotes` | Compare fares now (logged) |
| | `GET /routines/{id}/forecast?day=` | Leave-by forecast for a day |
| | `GET /routines/{id}/quotes/history` | Logged prices |
| Booking | `POST /quotes/{id}/book` | Book a fresh, bookable quote |
| | `GET /bookings`, `GET /bookings/summary` | Ride history, this month's spend and savings |
| Reminders | `GET/PATCH /me/reminders` | Check-in time and morning-alert lead time |
| | `GET /push/public-key` | VAPID key for subscribing |
| | `POST/DELETE /push/subscriptions` | Turn reminders on or off for a device |
| | `POST /push/test` | Send a test notification |
| | `GET /checkins?day=`, `PUT /checkins/{routine}/{day}` | Going, skipping, or a different time for one day |
| | `POST /notifications/action` | Notification buttons (one-time token) |

## Testing

```bash
cd backend
pytest -q          # 39 tests, SQLite in memory, no Redis or network needed
```

- **Stage 1:** ownership checks (IDOR), validation, PATCH semantics, provider behaviour
- **Stage 2:** forecast from estimates and from history, booking rules (estimate-only, stale, double, someone else's quote), spend and savings, place search
- **Stage 3:** check-in timing and once-only sending, skip and change-time flows, morning pre-load and book-from-notification, 5-minute price logging, push subscription cleanup

The reminder engine takes the clock and the push sender as arguments, so tests can say "it's Monday, 9 pm" without Celery, Redis or a phone. GitHub Actions runs the tests and the frontend build on every push.

## Project structure

```
backend/
  app/
    main.py          FastAPI app, CORS, routers
    config.py        settings from environment variables
    models.py        tables: users, places, routines, quotes, bookings, push_subscriptions, checkins
    schemas.py       request and response shapes
    routers/         users, places, places_search, routines, quotes, bookings, reminders
    services/        quotes, forecast, bookings, reminders, push
    providers/       ride provider adapters: base interface, mock meter, mock surge app
    worker.py        Celery app and the once-a-minute tick
    scripts/         make_vapid_keys.py
  alembic/versions/  0001 tables · 0002 bookings · 0003 reminders
  tests/             test_api.py · test_stage2.py · test_reminders.py
frontend/
  public/sw.js       service worker: shows reminders, handles their buttons
  src/
    screens/         Welcome, Setup, Today, Routines, RemindersCard, CheckIn, Rides
    api.ts           typed API client
    push.ts          notification permission and Web Push subscription
    components.tsx   meter digits, place search, tab bar
    styles.css       the design system
docker-compose.yml   mysql, redis, api, worker, beat
WALKTHROUGH.md       how every part of the code works, with questions to test yourself
```

## Security notes

- **Auth is a development stand-in.** Requests identify the user with an `X-User-Id` header, and sign-in is by phone number with no OTP. This is deliberate for this stage and is replaced by phone OTP and JWT next. Every route already goes through one dependency (`get_current_user`), so that swap happens in one file.
- **Ownership on every query.** Places, routines, quotes and bookings are always fetched by id *and* owner, and return `404` (not `403`) for someone else's, so ids can't be probed.
- **Notification buttons use one-time tokens.** The service worker has no login, so each notification carries a random token. Only its SHA-256 hash is stored, it works for one action once, and bookings still pass every normal check.
- **Secrets stay out of git.** `.env` is ignored. The VAPID private key and database passwords live only there.

## Limitations

- **Fares are mock data** until a real provider adapter exists.
- **Not an alarm.** Web notifications can't ring through silent mode. The morning alert vibrates and stays on screen. A true alarm needs a native Android app.
- **iPhone:** web notifications work only from the Home Screen app (iOS 16.4+), and don't show action buttons, so tapping opens the app instead.
- **HTTPS needed** for notifications on a real phone.

## Roadmap

- [x] Places, routines, fare comparison and price logging
- [x] Leave-by forecast, booking, monthly spend, web app
- [x] Night check-in, morning alert, book from the notification (Celery, Redis, Web Push)
- [ ] Phone OTP and JWT auth
- [ ] Real Namma Yatri / Beckn adapter for live fares and booking
- [ ] Native Android app for alarm-style alerts
- [ ] Trip sharing with a trusted contact

---

<div align="center">
Built by <strong>TM Varsha</strong>, B.Tech CSE, REVA University, Bengaluru.
</div>
