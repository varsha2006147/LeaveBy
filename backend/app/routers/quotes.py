from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import Quote
from app.providers.base import Location, RideProvider
from app.providers.registry import get_providers
from app.routers.routines import get_owned_routine
from app.schemas import AdhocQuoteRequest, ForecastOut, QuoteOut
from app.services.forecast import IST, forecast
from app.services.quotes import fetch_and_log_quotes

router = APIRouter(tags=["quotes"])
Providers = Annotated[list[RideProvider], Depends(get_providers)]


def loc(place) -> Location:
    return Location(float(place.lat), float(place.lng))


@router.post("/routines/{routine_id}/quotes", response_model=list[QuoteOut])
def quote_routine(routine_id: int, user: CurrentUser, db: DbSession, providers: Providers):
    """Fetch live quotes for a saved routine. Every quote is logged."""
    routine = get_owned_routine(db, user, routine_id)
    return fetch_and_log_quotes(
        db, providers, user.id, loc(routine.origin), loc(routine.destination), routine_id=routine.id
    )


@router.post("/quotes", response_model=list[QuoteOut])
def quote_adhoc(body: AdhocQuoteRequest, user: CurrentUser, db: DbSession, providers: Providers):
    """One-off comparison for any two points, not tied to a routine."""
    return fetch_and_log_quotes(
        db,
        providers,
        user.id,
        Location(float(body.origin_lat), float(body.origin_lng)),
        Location(float(body.destination_lat), float(body.destination_lng)),
    )


@router.get("/routines/{routine_id}/quotes/history", response_model=list[QuoteOut])
def quote_history(
    routine_id: int,
    user: CurrentUser,
    db: DbSession,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
):
    routine = get_owned_routine(db, user, routine_id)
    since = datetime.now(timezone.utc) - timedelta(days=days)
    return db.scalars(
        select(Quote)
        .where(Quote.routine_id == routine.id, Quote.fetched_at >= since)
        .order_by(Quote.fetched_at.desc())
    ).all()


@router.get("/routines/{routine_id}/forecast", response_model=ForecastOut)
def leave_by_forecast(
    routine_id: int,
    user: CurrentUser,
    db: DbSession,
    providers: Providers,
    day: date | None = None,
):
    """Expected cheapest auto fare for every 5 minutes around the usual time, and when to leave."""
    routine = get_owned_routine(db, user, routine_id)
    try:
        return forecast(db, providers, routine, day or datetime.now(IST).date())
    except LookupError as e:
        raise HTTPException(503, str(e))
