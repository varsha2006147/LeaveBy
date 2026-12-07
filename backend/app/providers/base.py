"""The provider adapter interface.

Every ride source (mock, Namma Yatri, estimates for other apps) implements
RideProvider. The rest of the app only ever talks to this interface, so
adding or swapping a provider never touches routes or services.

This is the "Adapter" design pattern plus "program to an interface".
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class Location:
    lat: float
    lng: float


@dataclass(frozen=True)
class ProviderQuote:
    """What a provider returns. Plain data, no database involved."""

    provider: str
    vehicle_type: str
    price: Decimal
    eta_minutes: int
    distance_km: Decimal
    bookable: bool  # can we book through our app, or estimate-only?


class RideProvider(ABC):
    name: str
    supports_booking: bool = False
    # Mock providers say so, so the app can label their bookings as practice runs.
    is_mock: bool = False

    @abstractmethod
    def get_quotes(self, origin: Location, destination: Location, at: datetime) -> list[ProviderQuote]:
        """Return current quotes for a trip. `at` is the request time (UTC)."""

    def book(self, quote: ProviderQuote) -> str:
        """Book a ride and return a booking reference. Implemented in a later stage."""
        raise NotImplementedError(f"{self.name} does not support booking")
