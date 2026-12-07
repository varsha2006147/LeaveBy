"""Pydantic schemas: the shape of data going IN to and OUT of the API.

Why separate from models.py?
- Models describe database tables. Schemas describe the API contract.
- They differ on purpose: clients send "days": ["mon", "tue"], the DB stores
  a bitmask. Clients never send an id or user_id; the server decides those.

Naming convention:
    XCreate -> request body for POST
    XUpdate -> request body for PATCH (every field optional)
    XOut    -> response body
"""
from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

DAY_NAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

Lat = Annotated[Decimal, Field(ge=-90, le=90)]
Lng = Annotated[Decimal, Field(ge=-180, le=180)]


def days_to_mask(days: list[str]) -> int:
    return sum(1 << DAY_NAMES.index(d) for d in set(days))


def mask_to_days(mask: int) -> list[str]:
    return [d for i, d in enumerate(DAY_NAMES) if mask & (1 << i)]


# ---------- Users ----------
class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str = Field(pattern=r"^\+?[0-9]{10,14}$")


class SessionRequest(BaseModel):
    phone: str = Field(pattern=r"^\+?[0-9]{10,14}$")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # lets Pydantic read ORM objects

    id: int
    name: str
    phone: str


# ---------- Places ----------
class PlaceCreate(BaseModel):
    label: str = Field(min_length=1, max_length=50)
    address: str = Field(min_length=1, max_length=255)
    lat: Lat
    lng: Lng


class PlaceUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=50)
    address: str | None = Field(default=None, min_length=1, max_length=255)
    lat: Lat | None = None
    lng: Lng | None = None


class PlaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    label: str
    address: str
    lat: Decimal
    lng: Decimal


# ---------- Routines ----------
def _validate_days(v: list[str] | None) -> list[str] | None:
    if v is None:
        return v
    v = [d.lower() for d in v]
    bad = [d for d in v if d not in DAY_NAMES]
    if bad:
        raise ValueError(f"invalid day(s) {bad}; use {DAY_NAMES}")
    if not v:
        raise ValueError("at least one day is required")
    return v


class RoutineCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    origin_place_id: int
    destination_place_id: int
    departure_time: time  # local time, e.g. "08:15"
    days: list[str]

    _check_days = field_validator("days")(_validate_days)


class RoutineUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    origin_place_id: int | None = None
    destination_place_id: int | None = None
    departure_time: time | None = None
    days: list[str] | None = None
    active: bool | None = None

    _check_days = field_validator("days")(_validate_days)


class RoutineOut(BaseModel):
    id: int
    name: str
    origin: PlaceOut
    destination: PlaceOut
    departure_time: time
    days: list[str]
    active: bool

    @classmethod
    def from_model(cls, r) -> "RoutineOut":
        return cls(
            id=r.id,
            name=r.name,
            origin=PlaceOut.model_validate(r.origin),
            destination=PlaceOut.model_validate(r.destination),
            departure_time=r.departure_time,
            days=mask_to_days(r.days_mask),
            active=r.active,
        )


# ---------- Quotes ----------
class AdhocQuoteRequest(BaseModel):
    origin_lat: Lat
    origin_lng: Lng
    destination_lat: Lat
    destination_lng: Lng


class QuoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider: str
    vehicle_type: str
    price: Decimal
    eta_minutes: int
    bookable: bool
    distance_km: Decimal
    fetched_at: datetime


# ---------- Leave-by forecast ----------
class ForecastSlot(BaseModel):
    time: time  # local departure time
    price: Decimal  # cheapest auto fare expected if you leave at `time`
    source: str  # "history" (your own logged prices) or "estimate" (providers' current pricing)
    samples: int  # how many logged prices the history figure is based on (0 for estimates)


class ForecastOut(BaseModel):
    routine_id: int
    date: str  # YYYY-MM-DD the forecast is for
    usual_time: time
    usual_price: Decimal
    leave_by: time
    leave_by_price: Decimal
    saving: Decimal  # usual_price - leave_by_price, never negative
    late_time: time
    late_price: Decimal  # what it costs if you leave 15 minutes after your usual time
    slots: list[ForecastSlot]


# ---------- Bookings ----------
class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    routine_id: int | None
    provider: str
    vehicle_type: str
    price: Decimal
    alt_price: Decimal | None
    reference: str
    simulated: bool
    created_at: datetime


class SpendSummary(BaseModel):
    month: str  # YYYY-MM
    rides: int
    spent: Decimal
    saved: Decimal  # sum of (alt_price - price) where the booking was cheaper than the alternative
    average_fare: Decimal | None


# ---------- Place search ----------
class PlaceSearchResult(BaseModel):
    name: str
    address: str
    lat: Decimal
    lng: Decimal


# ---------- Reminders (stage 3) ----------
class ReminderSettings(BaseModel):
    checkin_time: time  # night-before check-in, local time
    remind_minutes: int = Field(ge=0, le=60)  # morning alert this many minutes before leave-by
    devices: int = 0  # how many browsers/phones get notifications (read-only)


class ReminderSettingsUpdate(BaseModel):
    checkin_time: time | None = None
    remind_minutes: int | None = Field(default=None, ge=0, le=60)


class PushKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class PushSubscriptionIn(BaseModel):
    endpoint: str = Field(max_length=500, pattern=r"^https://")
    keys: PushKeys


class CheckInOut(BaseModel):
    routine: RoutineOut
    day: date
    status: str  # pending | going | skipped
    departure_time: time  # the time for this day (override, or the routine's usual)
    is_override: bool
    planned_leave_by: time | None


class CheckInUpdate(BaseModel):
    status: str = Field(pattern=r"^(going|skipped)$")
    departure_time: time | None = None  # leave at a different time just this once


class NotificationAction(BaseModel):
    token: str = Field(min_length=10, max_length=100)
    action: str = Field(pattern=r"^(going|skip|book)$")


class NotificationActionResult(BaseModel):
    ok: bool
    message: str
    booking: BookingOut | None = None
