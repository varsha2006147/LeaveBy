"""Reminder endpoints: notification settings, push subscriptions, check-ins,
and the token-based actions that notification buttons call."""
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select

from app.config import settings
from app.deps import CurrentUser, DbSession
from app.models import CheckIn, PushSubscription, Routine
from app.providers.base import RideProvider
from app.providers.registry import get_providers
from app.routers.routines import get_owned_routine
from app.schemas import (
    BookingOut,
    CheckInOut,
    CheckInUpdate,
    NotificationAction,
    NotificationActionResult,
    PushSubscriptionIn,
    ReminderSettings,
    ReminderSettingsUpdate,
    RoutineOut,
)
from app.services.bookings import BookingError, book_quote
from app.services.forecast import IST
from app.services.push import PushNotConfigured, send_to_user, webpush_sender
from app.services.reminders import departure_for, get_checkin, hash_token, runs_on

router = APIRouter(tags=["reminders"])
Providers = Annotated[list[RideProvider], Depends(get_providers)]


def get_sender():
    """The push sender as a dependency, so tests can swap in a fake one."""
    return webpush_sender


# ---------- settings ----------
def _settings(db, user) -> ReminderSettings:
    devices = db.scalar(select(func.count(PushSubscription.id)).where(PushSubscription.user_id == user.id))
    return ReminderSettings(checkin_time=user.checkin_time, remind_minutes=user.remind_minutes, devices=devices or 0)


@router.get("/me/reminders", response_model=ReminderSettings)
def get_reminders(user: CurrentUser, db: DbSession):
    return _settings(db, user)


@router.patch("/me/reminders", response_model=ReminderSettings)
def update_reminders(body: ReminderSettingsUpdate, user: CurrentUser, db: DbSession):
    for field, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(user, field, value)
    db.commit()
    return _settings(db, user)


# ---------- push subscriptions ----------
@router.get("/push/public-key")
def public_key():
    if not settings.vapid_public_key:
        raise HTTPException(503, "Notifications aren't set up on this server yet (no VAPID keys).")
    return {"key": settings.vapid_public_key}


@router.post("/push/subscriptions", status_code=status.HTTP_201_CREATED)
def subscribe(body: PushSubscriptionIn, user: CurrentUser, db: DbSession):
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    if sub is None:
        sub = PushSubscription(endpoint=body.endpoint)
        db.add(sub)
    # Same browser, new account: the subscription follows whoever signed in last.
    sub.user_id, sub.p256dh, sub.auth = user.id, body.keys.p256dh, body.keys.auth
    db.commit()
    return {"ok": True}


@router.delete("/push/subscriptions", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(user: CurrentUser, db: DbSession, endpoint: Annotated[str, Query(max_length=500)]):
    sub = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == endpoint, PushSubscription.user_id == user.id))
    if sub:
        db.delete(sub)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/push/test")
def test_push(user: CurrentUser, db: DbSession, sender=Depends(get_sender)):
    try:
        sent = send_to_user(db, user.id, {
            "type": "test",
            "title": "LeaveBy reminders are on",
            "body": "This is how your night check-in and morning alert will arrive.",
            "tag": "test",
            "url": "/routines",
            "actions": [],
        }, sender)
    except PushNotConfigured as e:
        raise HTTPException(503, str(e))
    if not sent:
        raise HTTPException(409, "No device has notifications turned on. Turn them on first.")
    return {"sent": sent}


# ---------- check-ins ----------
def _checkin_out(ci: CheckIn, routine: Routine) -> CheckInOut:
    return CheckInOut(
        routine=RoutineOut.from_model(routine),
        day=ci.day,
        status=ci.status,
        departure_time=departure_for(ci, routine),
        is_override=ci.departure_time is not None,
        planned_leave_by=ci.planned_leave_by,
    )


@router.get("/checkins", response_model=list[CheckInOut])
def list_checkins(user: CurrentUser, db: DbSession, day: date | None = None):
    """Check-ins for every active routine that runs on `day` (default: tomorrow in India)."""
    day = day or (datetime.now(IST).date() + timedelta(days=1))
    routines = db.scalars(select(Routine).where(Routine.user_id == user.id, Routine.active.is_(True)).order_by(Routine.departure_time)).all()
    out = []
    for r in routines:
        if not runs_on(r, day):
            continue
        ci = db.scalar(select(CheckIn).where(CheckIn.routine_id == r.id, CheckIn.day == day))
        out.append(_checkin_out(ci, r) if ci else CheckInOut(
            routine=RoutineOut.from_model(r), day=day, status="pending",
            departure_time=r.departure_time, is_override=False, planned_leave_by=None,
        ))
    return out


@router.put("/checkins/{routine_id}/{day}", response_model=CheckInOut)
def answer_checkin(routine_id: int, day: date, body: CheckInUpdate, user: CurrentUser, db: DbSession):
    routine = get_owned_routine(db, user, routine_id)
    today = datetime.now(IST).date()
    if day < today or day > today + timedelta(days=7):
        raise HTTPException(422, "You can only plan the next 7 days.")
    ci = get_checkin(db, routine, day)
    ci.status = body.status
    ci.departure_time = body.departure_time
    ci.planned_leave_by = None  # recompute with the new time
    ci.morning_sent_at = None if day > today else ci.morning_sent_at
    db.commit()
    return _checkin_out(ci, routine)


# ---------- notification buttons ----------
@router.post("/notifications/action", response_model=NotificationActionResult)
def notification_action(body: NotificationAction, db: DbSession, providers: Providers):
    """Called by the service worker when a notification button is tapped.

    No X-User-Id here: the notification carries a one-time token instead, and only
    its hash is stored. A token works once, and only for the action it was made for.
    """
    h = hash_token(body.token)
    if body.action in ("going", "skip"):
        ci = db.scalar(select(CheckIn).where(CheckIn.checkin_token_hash == h))
        if ci is None:
            raise HTTPException(404, "This reminder has expired. Open LeaveBy to change your plan.")
        ci.status = "going" if body.action == "going" else "skipped"
        ci.checkin_token_hash = None  # one use only
        db.commit()
        label = ci.routine.destination.label
        msg = f"Done. We'll remind you before you leave for {label}." if ci.status == "going" else f"Okay, no {label} reminder tomorrow."
        return NotificationActionResult(ok=True, message=msg)

    ci = db.scalar(select(CheckIn).where(CheckIn.book_token_hash == h))
    if ci is None or ci.book_quote_id is None:
        raise HTTPException(404, "This fare has expired. Open LeaveBy for fresh prices.")
    ci.book_token_hash = None  # one use only, even if the booking fails below
    db.commit()
    try:
        booking = book_quote(db, providers, ci.user_id, ci.book_quote_id, now=datetime.now(timezone.utc))
    except BookingError as e:
        raise HTTPException(e.status, str(e))
    return NotificationActionResult(ok=True, message=f"Booked. Reference {booking.reference}.", booking=BookingOut.model_validate(booking))
