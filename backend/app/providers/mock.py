"""Mock providers: fake but realistic ride sources for development.

They let the whole app work before any real integration exists.

- MockMeterProvider behaves like Namma Yatri: fixed meter-style fare, no surge,
  bookable through our app.
- MockSurgeProvider behaves like an aggregator: base fare plus a surge that
  rises through the morning peak. This is what makes "leaving 5 minutes late
  costs more" show up in the data.

All fare numbers are ILLUSTRATIVE, not real tariffs.
"""
import math
import random
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from app.providers.base import Location, ProviderQuote, RideProvider

IST = ZoneInfo("Asia/Kolkata")
ROAD_FACTOR = 1.3  # roads are longer than a straight line


def road_distance_km(a: Location, b: Location) -> float:
    """Haversine (straight-line) distance on Earth, scaled up for roads."""
    r = 6371.0
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp, dl = p2 - p1, math.radians(b.lng - a.lng)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h)) * ROAD_FACTOR


def meter_fare(km: float, min_fare: float = 36.0, min_km: float = 2.0, per_km: float = 18.0) -> float:
    return min_fare + max(0.0, km - min_km) * per_km


def money(x: float) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _rng(provider: str, at: datetime) -> random.Random:
    """Seeded per provider per minute: same minute -> same 'random' result.
    Keeps results reproducible, which makes testing possible."""
    return random.Random(f"{provider}:{at.strftime('%Y%m%d%H%M')}")


class MockMeterProvider(RideProvider):
    name = "mock_meter"
    supports_booking = True

    def get_quotes(self, origin, destination, at):
        km = road_distance_km(origin, destination)
        rng = _rng(self.name, at)
        return [
            ProviderQuote(
                provider=self.name,
                vehicle_type="auto",
                price=money(meter_fare(km)),
                eta_minutes=rng.randint(2, 9),
                distance_km=money(km),
                bookable=True,
            )
        ]


class MockSurgeProvider(RideProvider):
    name = "mock_surge"
    supports_booking = False  # estimate-only, like a closed app

    @staticmethod
    def surge_multiplier(local: datetime) -> float:
        """Morning peak: surge climbs from 08:00 to a high at 09:30, then eases.
        Evening peak 17:30-20:00 is a flat 1.3x."""
        minutes = local.hour * 60 + local.minute
        if 8 * 60 <= minutes < 10 * 60:
            peak = 9 * 60 + 30
            return 1.0 + 0.5 * (1 - abs(minutes - peak) / 90)
        if 17 * 60 + 30 <= minutes < 20 * 60:
            return 1.3
        return 1.0

    def get_quotes(self, origin, destination, at):
        km = road_distance_km(origin, destination)
        local = at.astimezone(IST)
        rng = _rng(self.name, at)
        surge = self.surge_multiplier(local)
        noise = rng.uniform(0.95, 1.05)  # real prices wobble a little
        quotes = []
        for vehicle, base_mult in (("auto", 1.1), ("bike", 0.6)):
            price = meter_fare(km) * base_mult * surge * noise
            quotes.append(
                ProviderQuote(
                    provider=self.name,
                    vehicle_type=vehicle,
                    price=money(price),
                    eta_minutes=rng.randint(1, 7),
                    distance_km=money(km),
                    bookable=False,
                )
            )
        return quotes
