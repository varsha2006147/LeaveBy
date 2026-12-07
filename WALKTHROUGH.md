# LeaveBy, stage 1 walkthrough: understand what was built

Read this with the code open. Each section ends with **explain-back questions**.
If you can answer them out loud without looking, you own that part. If not,
that's exactly what to ask about next.

Suggested order: run it → follow one request end to end → then go file by file.

---

## 0. First, follow ONE request through the whole system

`POST /routines/5/quotes` with header `X-User-Id: 1`:

1. **uvicorn** receives the HTTP request and hands it to the FastAPI `app` (`main.py`).
2. FastAPI matches the path to `quote_routine` in `routers/quotes.py`.
3. Before running it, FastAPI resolves its **dependencies**:
   - `DbSession` → calls `get_db()` → opens a SQLAlchemy session.
   - `CurrentUser` → calls `get_current_user()` → reads the header, loads the user, or returns 401.
   - `Providers` → calls `get_providers()` → the list of provider adapters.
4. `get_owned_routine()` loads routine 5 **only if it belongs to user 1**, else 404.
5. `fetch_and_log_quotes()` (`services/quotes.py`) asks every provider for quotes,
   saves each one as a `Quote` row, commits, returns them sorted by price.
6. FastAPI converts the ORM rows to JSON using `response_model=list[QuoteOut]`.
7. `get_db()`'s `finally` closes the session.

**Questions**
- What runs before your route function's body, and in what order?
- Where would you add a log line to record every fare comparison? Why there?

---

## 1. `models.py` vs `schemas.py`

**Models** = database tables. **Schemas** = the API contract. They differ on purpose:

| | API (schema) | Database (model) |
|---|---|---|
| Days | `["mon", "fri"]` | `days_mask = 17` (bitmask) |
| Who owns it | never sent by client | `user_id` set from the authenticated user |
| Routine places | full nested `origin` object | `origin_place_id` integer |

If the client could send `user_id`, any user could create data for any other user.
Keeping input schemas separate is a security decision, not just tidiness.

**Bitmask:** Mon=1, Tue=2, Wed=4, Thu=8, Fri=16, Sat=32, Sun=64.
Mon + Fri = 1 + 16 = 17. "Does it run Friday?" → `mask & 16 != 0`.

**Money and coordinates use `Numeric`, never `Float`.** `0.1 + 0.2` in floating
point is `0.30000000000000004`. Prices must be exact.

**Questions**
- Why does `RoutineCreate` have no `user_id` field?
- What is the `days_mask` for Mon–Fri? For weekends only?
- `Routine.origin_place_id` uses `ondelete="RESTRICT"` but `Place.user_id` uses `CASCADE`. Why different?
- Why is there an index on `(routine_id, fetched_at)` and not just `routine_id`?

---

## 2. Ownership checks (the most important security idea here)

Every "get one thing" goes through `get_owned_place()` / `get_owned_routine()`,
which filter by **both** id **and** `user_id` in one query.

Without that, user 2 could request `/routines/5` and read user 1's home address.
That bug is called **IDOR** (Insecure Direct Object Reference), and it's one of
the most common real-world API vulnerabilities.

It returns **404, not 403**, so an attacker can't even learn that routine 5 exists.

`check_places()` also verifies that both places in a new routine belong to you.
`test_cannot_build_routine_on_someone_elses_place` proves it.

**Questions**
- What exactly would break if `get_owned_routine` only filtered by `Routine.id`?
- Why 404 instead of 403?
- `X-User-Id` header auth is insecure. What can an attacker do with it right now,
  and why is it still okay to have during development?

---

## 3. Dependency injection (`Depends`)

`deps.py` defines `DbSession` and `CurrentUser` using `Annotated[..., Depends(...)]`.
Routes just declare them as parameters and FastAPI supplies them.

Two payoffs you can already see:
- **Swapping auth later** touches one function (`get_current_user`), not every route.
- **Testing**: `conftest.py` uses `app.dependency_overrides[get_db] = ...` to point
  the whole app at an in-memory SQLite DB. No code changes in the app.

`get_db` uses `yield` + `finally`: code before `yield` runs before the request,
code after runs after, even if the route raised an error. That guarantees
sessions are always closed (no connection leaks).

**Questions**
- How would you write a test that uses a fake provider that always returns ₹50?
  (Hint: `get_providers` is also a dependency.)
- What happens to the DB connection if a route raises an exception halfway through?

---

## 4. Provider adapters (`providers/`)

`RideProvider` is an abstract base class: any provider must implement `get_quotes()`.
The rest of the app never imports a specific provider; it just loops over the list.

- `MockMeterProvider`: meter-style fare, bookable. Stand-in for Namma Yatri.
- `MockSurgeProvider`: surge climbs from 08:00 to a peak at 09:30. Stand-in for an
  aggregator. This is what makes "leaving 10 minutes late costs more" appear in the data.
- `_rng()` seeds randomness by provider + minute, so results are reproducible and testable.

When the real Namma Yatri integration comes, it's one new file implementing
`RideProvider`, plus one line in `registry.py`.

Also note `fetch_and_log_quotes` wraps each provider in try/except: one provider
being down must not break the comparison.

**Questions**
- What's the difference between `supports_booking` and the `bookable` field on a quote?
- Why is the quote logic in `services/` and not inside the route? (Hint: stage 3, Celery.)
- Why seed the random generator instead of using pure randomness?

---

## 5. PATCH done right

```python
for field, value in body.model_dump(exclude_unset=True).items():
```

`exclude_unset=True` returns only fields the client actually sent. So
`PATCH {"departure_time": "08:05"}` changes the time and nothing else.
Without it, every field you didn't send would be overwritten with `None`.

**Questions**
- What's the difference between PUT and PATCH?
- What's the difference between a field being *unset* and being set to `null`?

---

## 6. Alembic migrations

`models.py` describes what tables *should* look like. Alembic generates scripts that
change a real database from its current state to that shape, in versioned steps.

- `alembic/versions/0001_initial_tables.py` creates the four tables.
- `alembic upgrade head` applies any migrations not yet applied (the container runs this on start).
- Alembic tracks what's applied in a table called `alembic_version`.

Workflow when you change a model later:
```bash
docker compose exec api alembic revision --autogenerate -m "add notes to routine"
# READ the generated file. Autogenerate misses some things (renames, some constraints).
docker compose exec api alembic upgrade head
```

**Questions**
- Why not just call `Base.metadata.create_all()` on startup? (Hint: what happens when
  you add a column to a table that already has a month of data?)
- Where does Alembic get the database URL from?

---

## 7. Docker

### Dockerfile
- `FROM python:3.12-slim`: the base image.
- `COPY requirements.txt` **then** `pip install` **then** `COPY . .`: layer caching.
  Editing code doesn't re-run the slow install step.
- `USER appuser`: don't run as root.
- `--host 0.0.0.0`: listen on all interfaces. `127.0.0.1` inside a container is
  only reachable from inside that container.

### docker-compose.yml
- Two services, `mysql` and `api`, on a private network. The API connects to host
  **`mysql`** (the service name), not `localhost`.
- `ports: "3307:3306"`: host port 3307 → container port 3306.
- `volumes: mysql_data`: a named volume, so the database survives `docker compose down`.
- `healthcheck` + `depends_on: condition: service_healthy`: the API waits until MySQL
  is actually accepting queries, not just until its container has started.
- The `./backend:/app` bind mount + `--reload` is a dev convenience: edit code on your
  laptop, the server restarts inside the container.

**Questions**
- Inside the `api` container, why does `localhost:3306` NOT reach MySQL?
- What's the difference between an image and a container?
- What's the difference between `docker compose down` and `docker compose down -v`?
- If you change `requirements.txt`, what do you need to run? If you change `routers/places.py`?
- Why is `.env` in `.gitignore` but `.env.example` committed?

---

## 8. Tests (`tests/`)

14 tests, three kinds:
- **Happy paths**: create, list, patch, quote + history.
- **Validation**: bad days, same origin/destination, duplicate phone, deleting a place in use.
- **Security**: another user can't read, delete, or quote your routine, or build a routine on your place.

Plus provider tests, including the one that matters most for the product:
`test_leaving_later_in_morning_peak_costs_more`.

**Exercise:** write one test yourself: updating a routine to use a place you don't
own should return 404. Then run `pytest -q`.

---

## 9. Stage 2: the leave-by forecast, booking, and the app

Follow the same habit: run it, follow one request, then read the files.

### `services/forecast.py`: "when should I leave?"

`GET /routines/5/forecast?day=2026-12-08` builds 13 slots: 30 minutes before your usual time to 30 after, every 5 minutes. For each slot:

1. **History first.** It looks at quotes logged for this routine in the last 28 days, within ±2.5 minutes of that time of day, and takes the cheapest auto at each fetch. With at least 3 of those, it uses the **median**. Median, not mean, so one odd surge doesn't skew it.
2. **Estimate otherwise.** It asks every provider for a price *as if* it were that time. These are **not logged**, because nobody was shown them.

Then it recommends: the **latest** slot, no later than your usual time, within ₹5 of the cheapest. It only moves you earlier if that saves at least ₹5.

**Questions**
- Why must forecast estimates never be saved to the `quotes` table?
- With usual time 08:40, prices ₹100 at 08:15 and ₹103 at 08:30, which slot is recommended, and why not 08:15?
- Why does `_history_by_minute` add `tzinfo` to `fetched_at`? (Hint: SQLite.)

### `services/bookings.py`: booking safely

`POST /quotes/{id}/book` refuses, in order:
- someone else's quote → **404** (same IDOR rule as places),
- an estimate-only quote → **409**,
- a quote older than 10 minutes → **409** ("refresh prices"),
- a quote already booked → **409**. The database backs this up with `UNIQUE(quote_id)`, so two taps at once still can't double-book.

`alt_price` is the cheapest *other* provider's fare for the same vehicle from the **same fetch**. "You saved ₹X" is calculated per booking from data the user actually saw, never from a made-up "normal price".

`simulated` comes from `provider.is_mock`, so the app can say plainly that no auto is coming.

**Questions**
- Why compare `fetched_at` exactly when looking for `alt_price`?
- What would go wrong if the uniqueness check lived only in Python and not in the database?

### Mock providers got more realistic

`MockMeterProvider` now adds a **peak pickup tip** (₹0 before 08:00, rising to ₹30 by 09:15). `MockSurgeProvider` is slightly *below* meter off-peak, like an app discount. Together they reproduce the real pattern: leave late and pay more, even on "fixed" meter fares.

### Small things worth knowing
- `routers/places_search.py` proxies OpenStreetMap search, because Nominatim requires an identifying User-Agent that browsers can't set. It's included **before** `places.router` so `/places/search` isn't parsed as `/places/{place_id}`.
- `POST /users/session` is a **dev-only** sign-in by phone. It is exactly as insecure as `X-User-Id`, and is removed with real auth.
- `CORSMiddleware` lets the web app on `localhost:5173` call the API on `:8000`.

### `frontend/`
- `api.ts`: one typed function per endpoint. It sends `X-User-Id` from `localStorage`.
- `state.tsx`: the signed-in user and their routines, shared by every screen.
- `screens/Today.tsx`: forecast, the meter, the fare strip, live prices and booking.
- `format.ts`: time, rupees, days, and `nextRide()`, which decides whether to show today's or the next day's commute.

**Exercise:** add a "Leave in N minutes" countdown under the meter when the next ride is today. All the data you need is already in the forecast response.

---

## 10. Stage 3: reminders (Celery, Redis, Web Push)

### The moving parts

```
 Beat ──every minute──▶ Redis queue ──▶ Worker runs tick() ──▶ push service ──▶ phone
 (clock)                (broker)        (reminders.py)        (Google/Apple)    sw.js shows it
                                                                                  │ tap "Book"
 API  ◀──────────────── POST /notifications/action {token, action} ───────────────┘
```

- **Redis** holds tasks waiting to run.
- **Beat** puts a `tick` task on the queue once a minute. There must be only **one** Beat, or every reminder goes out twice.
- **Worker** runs `run_tick()`.

Why not a `while True` loop inside FastAPI? You'd run several API copies in production, and each would send its own reminders. Beat schedules each tick once, and workers scale separately from the web server.

### `services/reminders.py`: one tick

For each active routine, every minute:

1. **Night check-in** at your `checkin_time` (default 9 pm), if the routine runs tomorrow. It works out tomorrow's leave-by and sends "Going to College tomorrow? Leave by 8:15 to pay about ₹106", with **Yes** and **Skip** buttons.
2. **Price logging** every 5 minutes in the ±30-minute window on routine days, so the forecast learns your route even when you don't open the app.
3. **Morning alert** at `remind_minutes` before the leave-by time. It first **pre-loads** fresh fares (logged like any check), then sends "Leave by 8:15. Meter auto ₹106, 4 min away", with a **Book ₹106** button.

Each step writes to the day's **CheckIn** row (`checkin_sent_at`, `morning_sent_at`, `planned_leave_by`). That row is how a step runs **exactly once** even though the tick repeats every minute. It's also why a missed tick does no harm: the next one catches up, because every check is a time *window*, not an exact minute.

`run_tick(db, providers, sender, now)` takes the clock and the push sender as arguments. That's what lets the tests in `tests/test_reminders.py` say "it's Monday 9 pm" without Celery, Redis, or a phone.

### Web Push and VAPID

1. The browser subscribes using our **public** VAPID key. It gets back an endpoint URL on Google's, Mozilla's or Apple's push service, plus two encryption keys. We store all three (`PushSubscription`).
2. To send, `pywebpush` encrypts the payload for that browser and signs the request with our **private** key.
3. A `404`/`410` from the push service means the user unsubscribed, so we delete the row.

### Buttons that work without opening the app

The service worker (`frontend/public/sw.js`) has no login. Each notification carries a **one-time token**. The database stores only its SHA-256 **hash**, like a password. `POST /notifications/action` finds the CheckIn by hash, does exactly that one action, and clears the hash. A leaked or replayed token does nothing, and the booking still goes through every check from stage 2 (fresh quote, not already booked).

### Honest limits
- Web notifications can't ring like an alarm or get past silent mode. The morning alert vibrates and stays on screen (`requireInteraction`). A true alarm needs a native Android app.
- iPhone delivers web notifications only to apps added to the Home Screen (iOS 16.4+), and doesn't show action buttons. Tapping opens the app instead.

**Questions**
- What would happen if two Beat processes ran? Which column would still stop most duplicates, and why not all of them?
- Why does the morning alert fetch fares at send time instead of reusing last night's forecast price?
- Why store `hash(token)` rather than the token? What does an attacker who reads the database get?
- The check-in window is 30 minutes. What breaks if it's exactly one minute?

**Exercise:** add a third morning-alert button, "5 more minutes", that re-sends the alert 5 minutes later. Hint: a new token type, and moving `morning_sent_at` is all it needs.

---

## Known limitations (on purpose, fixed in later stages)

- **Auth is fake** (`X-User-Id`). Next: phone OTP + JWT.
- **Times**: DB datetimes are stored in UTC. `departure_time` is local (IST) wall-clock time.
- **Booking is simulated.** Only the mock meter provider "books", and bookings are marked `simulated`.
- **Reminders need HTTPS to reach a real phone.** Browsers only allow push on HTTPS (or localhost), so deploy, or use a tunnel like ngrok, to try it on your phone.
- **Mock fares are illustrative**, not real tariffs.

## What's next

| Stage | Adds |
|---|---|
| 2 | Real auth (OTP + JWT) |
| 3 | ✅ Redis + Celery + Beat: scheduled price logging, check-ins, pre-fetch, Web Push |
| 4 | Booking state machine (accepted, arriving, cancelled) |
| 5 | Web Push notifications |
| 6 | Real Namma Yatri / Beckn adapter |
