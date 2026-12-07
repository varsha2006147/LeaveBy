"""Quote business logic, kept out of the route handlers.

Routes deal with HTTP (parsing, status codes). Services deal with "what the
app does". Celery jobs in stage 3 will call fetch_and_log_quotes() directly,
with no HTTP involved; that's why it lives here and not in a router.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Quote
from app.providers.base import Location, RideProvider

log = logging.getLogger(__name__)


def fetch_and_log_quotes(
    db: Session,
    providers: list[RideProvider],
    user_id: int,
    origin: Location,
    destination: Location,
    routine_id: int | None = None,
    at: datetime | None = None,
) -> list[Quote]:
    at = at or datetime.now(timezone.utc)
    rows: list[Quote] = []
    for provider in providers:
        try:
            results = provider.get_quotes(origin, destination, at)
        except Exception:
            # One broken provider must not break the whole comparison.
            log.exception("provider %s failed", provider.name)
            continue
        for q in results:
            rows.append(
                Quote(
                    user_id=user_id,
                    routine_id=routine_id,
                    provider=q.provider,
                    vehicle_type=q.vehicle_type,
                    price=q.price,
                    eta_minutes=q.eta_minutes,
                    bookable=q.bookable,
                    distance_km=q.distance_km,
                    fetched_at=at,
                )
            )
    db.add_all(rows)
    db.commit()
    return sorted(rows, key=lambda r: r.price)  # cheapest first
