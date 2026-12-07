"""Database tables, as SQLAlchemy ORM models.

Relationships:
    User 1──* Place
    User 1──* Routine   (each routine points to an origin Place and a destination Place)
    Routine 1──* Quote  (every price we ever fetch is logged here — this is the
                         dataset v2's "leave earlier, save money" feature needs)
    Quote   1──1 Booking (a booking always starts from a specific quote the user saw)
    User    1──* PushSubscription (one per browser/phone that allowed notifications)
    Routine 1──* CheckIn  (one per routine per day: going? skipped? which time? what did we send?)
"""
from datetime import date, datetime, time, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(15), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Reminder settings. Local (IST) wall-clock time, like departure_time.
    checkin_time: Mapped[time] = mapped_column(Time, default=time(21, 0))  # night-before "going tomorrow?"
    remind_minutes: Mapped[int] = mapped_column(Integer, default=10)  # morning alert this long before leave-by

    places: Mapped[list["Place"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    routines: Mapped[list["Routine"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Place(Base):
    __tablename__ = "places"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(50))  # "Home", "College"
    address: Mapped[str] = mapped_column(String(255))
    # Numeric, not Float: floats can't represent decimals exactly.
    # 7 decimal places ≈ 1 cm precision, far more than we need.
    lat: Mapped[Decimal] = mapped_column(Numeric(10, 7))
    lng: Mapped[Decimal] = mapped_column(Numeric(10, 7))

    user: Mapped[User] = relationship(back_populates="places")


class Routine(Base):
    __tablename__ = "routines"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))  # "College commute"
    # RESTRICT: you can't delete a place a routine still uses.
    origin_place_id: Mapped[int] = mapped_column(ForeignKey("places.id", ondelete="RESTRICT"))
    destination_place_id: Mapped[int] = mapped_column(ForeignKey("places.id", ondelete="RESTRICT"))
    departure_time: Mapped[time] = mapped_column(Time)
    # Days stored as a bitmask: Mon=1, Tue=2, Wed=4 ... Sun=64.
    # Weekdays = 1+2+4+8+16 = 31. One integer column instead of a join table.
    days_mask: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="routines")
    origin: Mapped[Place] = relationship(foreign_keys=[origin_place_id])
    destination: Mapped[Place] = relationship(foreign_keys=[destination_place_id])


class Quote(Base):
    __tablename__ = "quotes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # Nullable: a quote can be an ad-hoc search, not tied to a routine.
    routine_id: Mapped[int | None] = mapped_column(
        ForeignKey("routines.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(50))
    vehicle_type: Mapped[str] = mapped_column(String(30))
    # Money as Numeric(8, 2), never Float. ₹123.45 must stay ₹123.45.
    price: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    eta_minutes: Mapped[int] = mapped_column(Integer)
    bookable: Mapped[bool] = mapped_column(Boolean)
    distance_km: Mapped[Decimal] = mapped_column(Numeric(6, 2))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    # The history query is "quotes for routine X, in time order" — index exactly that.
    __table_args__ = (Index("ix_quotes_routine_fetched", "routine_id", "fetched_at"),)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    routine_id: Mapped[int | None] = mapped_column(
        ForeignKey("routines.id", ondelete="SET NULL"), nullable=True
    )
    quote_id: Mapped[int] = mapped_column(ForeignKey("quotes.id", ondelete="RESTRICT"), unique=True)
    provider: Mapped[str] = mapped_column(String(50))
    vehicle_type: Mapped[str] = mapped_column(String(30))
    price: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    # The cheapest OTHER provider's price for the same vehicle at the same moment.
    # price vs alt_price is how "you saved ₹X" is calculated — honestly, per booking.
    alt_price: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    reference: Mapped[str] = mapped_column(String(64))
    # True when the provider is a mock: nothing real was ordered.
    simulated: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    # "This month's bookings for user X" is the summary query.
    __table_args__ = (Index("ix_bookings_user_created", "user_id", "created_at"),)


class PushSubscription(Base):
    """A browser's Web Push endpoint. The push service (Google/Mozilla/Apple) gives us
    the endpoint URL and two keys; we need all three to send an encrypted message."""

    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    endpoint: Mapped[str] = mapped_column(String(500), unique=True)
    p256dh: Mapped[str] = mapped_column(String(200))
    auth: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CheckIn(Base):
    """One row per routine per day. It is both the user's answer ("going at 8:30" /
    "skip") and the scheduler's memory of what it already did, so every step runs
    exactly once even though the scheduler ticks every minute."""

    __tablename__ = "checkins"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    routine_id: Mapped[int] = mapped_column(ForeignKey("routines.id", ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | going | skipped
    departure_time: Mapped[time | None] = mapped_column(Time, nullable=True)  # override for this day only
    planned_leave_by: Mapped[time | None] = mapped_column(Time, nullable=True)
    checkin_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    morning_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Notification buttons act without opening the app, so they carry a one-time token
    # instead of the user's id. We store only a hash, like a password.
    checkin_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    book_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    book_quote_id: Mapped[int | None] = mapped_column(ForeignKey("quotes.id", ondelete="SET NULL"), nullable=True)

    routine: Mapped[Routine] = relationship()

    __table_args__ = (UniqueConstraint("routine_id", "day", name="uq_checkin_routine_day"),)
