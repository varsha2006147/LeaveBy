"""Leave-by forecast: "if you leave at T, the cheapest auto will cost about ₹X".

For every 5-minute slot from 30 minutes before to 30 minutes after a routine's
usual time, we estimate the cheapest auto fare:

1. HISTORY first. If we have logged at least MIN_SAMPLES quotes for this routine
   within ±2.5 minutes of that time of day (last HISTORY_DAYS days), we use the
   median of the cheapest auto at each of those fetches. This is the user's own
   data, so it reflects their actual route and real surge patterns.
2. ESTIMATE otherwise: ask every provider for a quote *as if* it were that
   time today. Nothing is logged, because these aren't prices anyone was shown.

Then we recommend a leave-by time. Saving ₹2 isn't worth leaving 25 minutes
early, so we pick the LATEST slot (no later than the usual time) whose price is
within GOOD_ENOUGH of the cheapest one, and only suggest leaving early if it
saves at least MIN_SAVING.
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from statistics import median
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Quote, Routine
from app.providers.base import Location, RideProvider

IST = ZoneInfo("Asia/Kolkata")
STEP_MIN = 5
WINDOW_MIN = 30
HISTORY_DAYS = 28
MIN_SAMPLES = 3
GOOD_ENOUGH = Decimal("5")  # rupees
MIN_SAVING = Decimal("5")
LATE_MIN = 15


def _slots(usual: time, day: date) -> list[datetime]:
    start = datetime.combine(day, usual, tzinfo=IST) - timedelta(minutes=WINDOW_MIN)
    return [start + timedelta(minutes=STEP_MIN * i) for i in range(2 * WINDOW_MIN // STEP_MIN + 1)]


def _minute_of_day(dt: datetime) -> int:
    local = dt.astimezone(IST)
    return local.hour * 60 + local.minute


def _history_by_minute(db: Session, routine_id: int, now: datetime) -> dict[datetime, Decimal]:
    """Cheapest auto price per fetch, keyed by fetch time."""
    rows = db.execute(
        select(Quote.fetched_at, Quote.price).where(
            Quote.routine_id == routine_id,
            Quote.vehicle_type == "auto",
            Quote.fetched_at >= now - timedelta(days=HISTORY_DAYS),
        )
    ).all()
    cheapest: dict[datetime, Decimal] = {}
    for fetched_at, price in rows:
        if fetched_at.tzinfo is None:  # SQLite drops the timezone; values are stored in UTC
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        if fetched_at not in cheapest or price < cheapest[fetched_at]:
            cheapest[fetched_at] = price
    return cheapest


def _estimate(providers: list[RideProvider], origin: Location, dest: Location, at: datetime) -> Decimal | None:
    prices = []
    for p in providers:
        try:
            prices += [q.price for q in p.get_quotes(origin, dest, at.astimezone(timezone.utc)) if q.vehicle_type == "auto"]
        except Exception:  # one broken provider must not break the forecast
            continue
    return min(prices) if prices else None


def forecast(
    db: Session,
    providers: list[RideProvider],
    routine: Routine,
    day: date,
    now: datetime | None = None,
    usual: time | None = None,
) -> dict:
    """`usual` overrides the routine's departure time for this day (from a check-in)."""
    now = now or datetime.now(timezone.utc)
    usual = usual or routine.departure_time
    origin = Location(float(routine.origin.lat), float(routine.origin.lng))
    dest = Location(float(routine.destination.lat), float(routine.destination.lng))
    history = _history_by_minute(db, routine.id, now)

    slots = []
    for at in _slots(usual, day):
        target = _minute_of_day(at)
        nearby = [p for t, p in history.items() if abs(_minute_of_day(t) - target) <= STEP_MIN / 2]
        if len(nearby) >= MIN_SAMPLES:
            price, source, samples = Decimal(median(nearby)).quantize(Decimal("0.01")), "history", len(nearby)
        else:
            price, source, samples = _estimate(providers, origin, dest, at), "estimate", 0
        if price is not None:
            slots.append({"time": at.astimezone(IST).time().replace(tzinfo=None), "price": price, "source": source, "samples": samples})

    if not slots:
        raise LookupError("No provider returned an auto fare for this routine")

    usual_t = usual.replace(second=0, microsecond=0)
    by_time = {s["time"]: s for s in slots}
    usual_slot = by_time.get(usual_t) or min(slots, key=lambda s: abs(_dt(s["time"]) - _dt(usual_t)))
    before = [s for s in slots if s["time"] <= usual_t] or [usual_slot]
    floor = min(s["price"] for s in before)
    good = [s for s in before if s["price"] - floor <= GOOD_ENOUGH]
    pick = max(good, key=lambda s: s["time"])  # latest good-enough slot
    if usual_slot["price"] - pick["price"] < MIN_SAVING:
        pick = usual_slot
    late_t = (_dt(usual_t) + timedelta(minutes=LATE_MIN)).time()
    late = by_time.get(late_t) or slots[-1]

    return {
        "routine_id": routine.id,
        "date": day.isoformat(),
        "usual_time": usual_t,
        "usual_price": usual_slot["price"],
        "leave_by": pick["time"],
        "leave_by_price": pick["price"],
        "saving": max(Decimal("0"), usual_slot["price"] - pick["price"]),
        "late_time": late["time"],
        "late_price": late["price"],
        "slots": slots,
    }


def _dt(t: time) -> datetime:
    return datetime.combine(date(2000, 1, 1), t)
