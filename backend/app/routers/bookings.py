from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import Booking
from app.providers.base import RideProvider
from app.providers.registry import get_providers
from app.schemas import BookingOut, SpendSummary
from app.services.bookings import BookingError, book_quote, month_summary

router = APIRouter(tags=["bookings"])
Providers = Annotated[list[RideProvider], Depends(get_providers)]


@router.post("/quotes/{quote_id}/book", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def book(quote_id: int, user: CurrentUser, db: DbSession, providers: Providers):
    """Book the ride from a quote the user was just shown."""
    try:
        return book_quote(db, providers, user.id, quote_id)
    except BookingError as e:
        raise HTTPException(e.status, str(e))


@router.get("/bookings", response_model=list[BookingOut])
def list_bookings(user: CurrentUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=100)] = 20):
    return db.scalars(
        select(Booking).where(Booking.user_id == user.id).order_by(Booking.created_at.desc()).limit(limit)
    ).all()


@router.get("/bookings/summary", response_model=SpendSummary)
def summary(user: CurrentUser, db: DbSession):
    """This month's rides, spend, and money saved versus the next-cheapest option."""
    return month_summary(db, user.id)
