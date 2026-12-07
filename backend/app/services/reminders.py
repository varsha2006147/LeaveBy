"""The reminder engine. Celery Beat runs `run_tick` once a minute.

Each tick, for every active routine:

1. NIGHT CHECK-IN (at the user's checkin_time, default 21:00) if the routine runs tomorrow:
   "Going to College tomorrow? Leave by 8:15 to pay about ₹106." [Yes] [Skip tomorrow]

2. PRICE LOGGING every 5 minutes from 30 min before to 30 min after the departure time,
   on days the routine runs. This builds the user's own price history, so the forecast
   learns the route even on days the app isn't opened.

3. MORNING ALERT `remind_minutes` before the planned leave-by time, unless skipped:
   fetch fresh fares (pre-load), then "Leave by 8:15. Meter auto ₹106, 4 min away." [Book ₹106]

Every step records what it did on the day's CheckIn row, so a step runs exactly once
even though the tick runs every minute, and a missed tick just catches up on the next one.
The function takes `now` and `sender` as arguments, so tests can drive it without
Celery, Redis or a real push service.
"""
import hashlib
import logging
import secrets
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import CheckIn, Quote, Routine, User
from app.providers.base import Location, RideProvider
from app.services.forecast import IST, forecast
from app.services.push import Sender, send_to_user
from app.services.quotes import fetch_and_log_quotes

log = logging.getLogger(__name__)

CHECKIN_WINDOW = timedelta(minutes=30)  # send the check-in at most this late
PLAN_AHEAD = timedelta(minutes=90)  # work out today's leave-by this long before departure
LOG_WINDOW = timedelta(minutes=30)
LOG_EVERY_MIN = 5


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def runs_on(routine: Routine, day: date) -> bool:
    return bool(routine.days_mask & (1 << day.weekday()))


def at(day: date, t: time) -> datetime:
    return datetime.combine(day, t, tzinfo=IST)


def clock(t: time) -> str:
    return f"{t.hour % 12 or 12}:{t.minute:02d}"


def get_checkin(db: Session, routine: Routine, day: date) -> CheckIn:
    ci = db.scalar(select(CheckIn).where(CheckIn.routine_id == routine.id, CheckIn.day == day))
    if ci is None:
        ci = CheckIn(user_id=routine.user_id, routine_id=routine.id, day=day, status="pending")
        db.add(ci)
        db.flush()
    return ci


def departure_for(ci: CheckIn, routine: Routine) -> time:
    return ci.departure_time or routine.departure_time


def _loc(place) -> Location:
    return Location(float(place.lat), float(place.lng))


def _night_checkin(db, providers, sender, routine: Routine, user: User, now_local: datetime) -> bool:
    tomorrow = now_local.date() + timedelta(days=1)
    start = at(now_local.date(), user.checkin_time)
    if not (runs_on(routine, tomorrow) and start <= now_local < start + CHECKIN_WINDOW):
        return False
    ci = get_checkin(db, routine, tomorrow)
    if ci.checkin_sent_at or ci.status != "pending":
        return False  # already asked, or the user already answered in the app

    dep = departure_for(ci, routine)
    f = forecast(db, providers, routine, tomorrow, now=now_local.astimezone(timezone.utc), usual=dep)
    ci.planned_leave_by = f["leave_by"]
    token = secrets.token_urlsafe(24)
    ci.checkin_token_hash = hash_token(token)
    ci.checkin_sent_at = now_local.astimezone(timezone.utc)
    early = f["leave_by"] != f["usual_time"]
    body = (
        f"Leave by {clock(f['leave_by'])} to pay about ₹{round(f['leave_by_price'])} (₹{round(f['saving'])} less than {clock(dep)})."
        if early
        else f"Leaving at {clock(dep)} as usual, about ₹{round(f['usual_price'])}."
    )
    send_to_user(db, user.id, {
        "type": "checkin",
        "title": f"Going to {routine.destination.label} tomorrow?",
        "body": body,
        "tag": f"checkin-{routine.id}-{tomorrow}",
        "url": f"/checkin?day={tomorrow.isoformat()}",
        "actions": [{"action": "going", "title": "Yes, remind me"}, {"action": "skip", "title": "Skip tomorrow"}],
        "token": token,
        "api": settings.public_api_url,
    }, sender)
    return True


def _log_prices(db, providers, routine: Routine, ci: CheckIn, now_local: datetime) -> bool:
    dep = at(now_local.date(), departure_for(ci, routine))
    if ci.status == "skipped" or not (dep - LOG_WINDOW <= now_local <= dep + LOG_WINDOW):
        return False
    if now_local.minute % LOG_EVERY_MIN:
        return False
    recent = db.scalar(
        select(Quote.id).where(
            Quote.routine_id == routine.id,
            Quote.fetched_at >= now_local.astimezone(timezone.utc) - timedelta(minutes=LOG_EVERY_MIN - 1),
        )
    )
    if recent:
        return False
    fetch_and_log_quotes(db, providers, routine.user_id, _loc(routine.origin), _loc(routine.destination),
                         routine_id=routine.id, at=now_local.astimezone(timezone.utc))
    return True


def _morning_alert(db, providers, sender, routine: Routine, user: User, ci: CheckIn, now_local: datetime) -> bool:
    today = now_local.date()
    if ci.status == "skipped" or ci.morning_sent_at:
        return False
    dep = departure_for(ci, routine)
    if ci.planned_leave_by is None:
        if now_local < at(today, dep) - PLAN_AHEAD:
            return False
        ci.planned_leave_by = forecast(db, providers, routine, today, now=now_local.astimezone(timezone.utc), usual=dep)["leave_by"]
    send_at = at(today, ci.planned_leave_by) - timedelta(minutes=user.remind_minutes)
    if not (send_at <= now_local < at(today, dep) + timedelta(minutes=15)):
        return False

    # Pre-load: fresh fares right now, logged like any other check.
    quotes = fetch_and_log_quotes(db, providers, user.id, _loc(routine.origin), _loc(routine.destination),
                                  routine_id=routine.id, at=now_local.astimezone(timezone.utc))
    autos = [q for q in quotes if q.vehicle_type == "auto"]
    bookable = next((q for q in autos if q.bookable), None)  # quotes come sorted cheapest first
    ci.morning_sent_at = now_local.astimezone(timezone.utc)
    payload = {
        "type": "morning",
        "title": f"Leave by {clock(ci.planned_leave_by)}",
        "tag": f"morning-{routine.id}-{today}",
        "url": "/",
        "api": settings.public_api_url,
        "actions": [],
    }
    if bookable:
        token = secrets.token_urlsafe(24)
        ci.book_token_hash = hash_token(token)
        ci.book_quote_id = bookable.id
        payload["token"] = token
        payload["body"] = f"Meter auto to {routine.destination.label} is ₹{round(bookable.price)}, {bookable.eta_minutes} min away."
        payload["actions"] = [{"action": "book", "title": f"Book ₹{round(bookable.price)}"}]
    elif autos:
        payload["body"] = f"Autos to {routine.destination.label} from ₹{round(autos[0].price)} right now."
    else:
        payload["body"] = f"Time to head to {routine.destination.label}. Open LeaveBy to check fares."
    send_to_user(db, user.id, payload, sender)
    return True


def run_tick(db: Session, providers: list[RideProvider], sender: Sender, now: datetime | None = None) -> dict:
    now_local = (now or datetime.now(timezone.utc)).astimezone(IST).replace(second=0, microsecond=0)
    today = now_local.date()
    done = {"checkins": 0, "price_logs": 0, "morning": 0}
    routines = db.scalars(select(Routine).where(Routine.active.is_(True))).all()
    for r in routines:
        try:
            done["checkins"] += _night_checkin(db, providers, sender, r, r.user, now_local)
            if runs_on(r, today):
                ci = get_checkin(db, r, today)
                done["price_logs"] += _log_prices(db, providers, r, ci, now_local)
                done["morning"] += _morning_alert(db, providers, sender, r, r.user, ci, now_local)
            db.commit()
        except Exception:  # one user's problem must not stop everyone else's reminders
            db.rollback()
            log.exception("reminder tick failed for routine %s", r.id)
    return done

