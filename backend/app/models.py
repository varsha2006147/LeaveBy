"""Database tables, as SQLAlchemy ORM models.

Relationships:
    User 1──* Place
    User 1──* Routine   (each routine points to an origin Place and a destination Place)
    Routine 1──* Quote  (every price we ever fetch is logged here — this is the
                         dataset v2's "leave earlier, save money" feature needs)
"""
from datetime import datetime, time, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Time,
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
