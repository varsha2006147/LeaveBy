"""Booking business logic.

A booking always starts from a quote the user was actually shown. We check:
- the quote is theirs (ownership, as everywhere else),
- it's bookable through LeaveBy,
- it's fresh: fares move, so a quote older than QUOTE_TTL can't be booked,
- it hasn't been booked already (quote_id is UNIQUE on bookings).
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Booking, Quote
from app.providers.base import ProviderQuote, RideProvider

QUOTE_TTL = timedelta(minutes=10)


class BookingError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def book_quote(db: Session, providers: list[RideProvider], user_id: int, quote_id: int, now: datetime | None = None) -> Booking:
    now = now or datetime.now(timezone.utc)
    quote = db.scalar(select(Quote).where(Quote.id == quote_id, Quote.user_id == user_id))
    if quote is None:
        raise BookingError(404, "Quote not found")
    if not quote.bookable:
        raise BookingError(409, "This ride can't be booked through LeaveBy. Open the provider's app instead.")
    if now - _aware(quote.fetched_at) > QUOTE_TTL:
        raise BookingError(409, "This fare is more than 10 minutes old. Refresh prices and try again.")
    if db.scalar(select(Booking.id).where(Booking.quote_id == quote.id)):
        raise BookingError(409, "You already booked this ride.")
    provider = next((p for p in providers if p.name == quote.provider), None)
    if provider is None or not provider.supports_booking:
        raise BookingError(409, "This provider isn't available for booking right now.")

    # The cheapest OTHER provider's fare for the same vehicle, from the same fetch.
    alt_price = db.scalar(
        select(func.min(Quote.price)).where(
            Quote.user_id == user_id,
            Quote.fetched_at == quote.fetched_at,
            Quote.vehicle_type == quote.vehicle_type,
            Quote.provider != quote.provider,
        )
    )
    reference = provider.book(
        ProviderQuote(quote.provider, quote.vehicle_type, quote.price, quote.eta_minutes, quote.distance_km, True)
    )
    booking = Booking(
        user_id=user_id,
        routine_id=quote.routine_id,
        quote_id=quote.id,
        provider=quote.provider,
        vehicle_type=quote.vehicle_type,
        price=quote.price,
        alt_price=alt_price,
        reference=reference,
        simulated=provider.is_mock,
        created_at=now,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


def month_summary(db: Session, user_id: int, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    rows = db.scalars(select(Booking).where(Booking.user_id == user_id, Booking.created_at >= start)).all()
    spent = sum((b.price for b in rows), Decimal("0"))
    saved = sum((b.alt_price - b.price for b in rows if b.alt_price is not None and b.alt_price > b.price), Decimal("0"))
    return {
        "month": start.strftime("%Y-%m"),
        "rides": len(rows),
        "spent": spent,
        "saved": saved,
        "average_fare": (spent / len(rows)).quantize(Decimal("0.01")) if rows else None,
    }
