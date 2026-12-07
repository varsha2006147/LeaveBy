"""Stage 2: sign-in, place search, leave-by forecast, booking and spend."""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

import httpx
import pytest

from app.models import Booking, Quote
from app.providers.base import ProviderQuote, RideProvider
from app.providers.registry import get_providers
from app.main import app
from app.services import bookings as booking_service
from app.services.forecast import IST
from tests.conftest import make_user
from tests.test_api import setup_routine


# ---------- fake providers so prices are predictable ----------
class FlatMeter(RideProvider):
    """Bookable, always ₹100."""
    name = "meter"
    supports_booking = True
    is_mock = True

    def get_quotes(self, origin, destination, at):
        return [ProviderQuote(self.name, "auto", Decimal("100.00"), 4, Decimal("8.00"), True)]

    def book(self, quote):
        return "DEMO-TEST"


class PeakApp(RideProvider):
    """Estimate-only. ₹90 before 08:00 IST, ₹140 from 08:00."""
    name = "peak"

    def get_quotes(self, origin, destination, at):
        local = at.astimezone(IST)
        price = Decimal("90.00") if local.hour < 8 else Decimal("140.00")
        return [ProviderQuote(self.name, "auto", price, 3, Decimal("8.00"), False)]


@pytest.fixture
def fake_providers():
    app.dependency_overrides[get_providers] = lambda: [FlatMeter(), PeakApp()]
    yield
    app.dependency_overrides.pop(get_providers, None)


# ---------- sign-in ----------
def test_session_finds_user_by_phone(client):
    make_user(client, phone="9876543210")
    r = client.post("/users/session", json={"phone": "9876543210"})
    assert r.status_code == 200 and r.json()["name"] == "Varsha"
    assert client.post("/users/session", json={"phone": "9000000000"}).status_code == 404


def test_cors_allows_the_web_app(client):
    r = client.options("/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


# ---------- place search ----------
def test_place_search_proxies_nominatim(client, monkeypatch):
    h = make_user(client)

    def fake_get(url, params, headers, timeout):
        assert params["countrycodes"] == "in" and "LeaveBy" in headers["User-Agent"]
        return httpx.Response(200, json=[{"display_name": "REVA University, Yelahanka, Bengaluru", "lat": "13.1166", "lon": "77.6346"}],
                              request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    r = client.get("/places/search", params={"q": "reva"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()[0]["name"] == "REVA University" and r.json()[0]["address"].startswith("Yelahanka")


def test_place_search_route_does_not_clash_with_place_ids(client, monkeypatch):
    h = make_user(client)
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(200, json=[], request=httpx.Request("GET", "x")))
    assert client.get("/places/search?q=ab", headers=h).status_code == 200


# ---------- forecast ----------
def test_forecast_recommends_leaving_before_the_peak(client, fake_providers):
    h, _, _, routine = setup_routine(client)  # usual time 08:15
    r = client.get(f"/routines/{routine['id']}/forecast", params={"day": "2026-12-08"}, headers=h)
    assert r.status_code == 200, r.text
    f = r.json()
    assert len(f["slots"]) == 13 and f["slots"][0]["time"] == "07:45:00" and f["slots"][-1]["time"] == "08:45:00"
    assert all(s["source"] == "estimate" for s in f["slots"])
    # Before 08:00 the cheapest is ₹90; from 08:00 the meter's ₹100 wins over ₹140.
    assert Decimal(f["usual_price"]) == Decimal("100.00")
    assert f["leave_by"] == "07:55:00"  # latest slot at the ₹90 floor
    assert Decimal(f["saving"]) == Decimal("10.00")
    assert f["late_time"] == "08:30:00"


def test_forecast_keeps_usual_time_when_saving_is_tiny(client):
    class Steady(PeakApp):
        def get_quotes(self, origin, destination, at):
            local = at.astimezone(IST)
            return [ProviderQuote("s", "auto", Decimal("98.00") if local.hour < 8 else Decimal("100.00"), 3, Decimal("8"), False)]

    app.dependency_overrides[get_providers] = lambda: [Steady()]
    try:
        h, _, _, routine = setup_routine(client)
        f = client.get(f"/routines/{routine['id']}/forecast", params={"day": "2026-12-08"}, headers=h).json()
        assert f["leave_by"] == "08:15:00" and Decimal(f["saving"]) == 0
    finally:
        app.dependency_overrides.pop(get_providers, None)


def test_forecast_prefers_your_own_price_history(client, fake_providers):
    h, _, _, routine = setup_routine(client)
    # Log three past fetches at 08:15 IST where the cheapest auto was ₹70.
    from app.db import get_db
    db = next(app.dependency_overrides[get_db]())
    user_id = int(h["X-User-Id"])
    for d in (1, 2, 3):
        at = datetime.combine(date.today() - timedelta(days=d), time(8, 15), tzinfo=IST).astimezone(timezone.utc)
        db.add(Quote(user_id=user_id, routine_id=routine["id"], provider="meter", vehicle_type="auto", price=Decimal("70"),
                     eta_minutes=3, bookable=True, distance_km=Decimal("8"), fetched_at=at))
    db.commit()
    f = client.get(f"/routines/{routine['id']}/forecast", headers=h).json()
    usual = next(s for s in f["slots"] if s["time"] == "08:15:00")
    assert usual["source"] == "history" and usual["samples"] == 3 and Decimal(usual["price"]) == Decimal("70.00")


def test_forecast_is_owner_only(client, fake_providers):
    _, _, _, routine = setup_routine(client)
    other = make_user(client, phone="9000000001", name="Other")
    assert client.get(f"/routines/{routine['id']}/forecast", headers=other).status_code == 404


# ---------- booking ----------
def _quotes(client, h, routine_id):
    r = client.post(f"/routines/{routine_id}/quotes", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_book_a_bookable_quote_and_see_savings(client, fake_providers):
    h, _, _, routine = setup_routine(client)
    quotes = _quotes(client, h, routine["id"])
    meter = next(q for q in quotes if q["provider"] == "meter")
    r = client.post(f"/quotes/{meter['id']}/book", headers=h)
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["reference"] == "DEMO-TEST" and b["simulated"] is True
    assert b["routine_id"] == routine["id"]
    # alt_price = the other provider's auto at the same moment (₹90 or ₹140 depending on the clock)
    assert Decimal(b["alt_price"]) in (Decimal("90.00"), Decimal("140.00"))

    s = client.get("/bookings/summary", headers=h).json()
    assert s["rides"] == 1 and Decimal(s["spent"]) == Decimal("100.00")
    assert Decimal(s["saved"]) == max(Decimal("0"), Decimal(b["alt_price"]) - Decimal("100.00"))
    assert len(client.get("/bookings", headers=h).json()) == 1


def test_cannot_book_estimate_only_quote(client, fake_providers):
    h, _, _, routine = setup_routine(client)
    peak = next(q for q in _quotes(client, h, routine["id"]) if q["provider"] == "peak")
    r = client.post(f"/quotes/{peak['id']}/book", headers=h)
    assert r.status_code == 409 and "provider's app" in r.json()["detail"]


def test_cannot_book_twice_or_someone_elses_quote(client, fake_providers):
    h, _, _, routine = setup_routine(client)
    meter = next(q for q in _quotes(client, h, routine["id"]) if q["provider"] == "meter")
    assert client.post(f"/quotes/{meter['id']}/book", headers=h).status_code == 201
    assert client.post(f"/quotes/{meter['id']}/book", headers=h).status_code == 409
    other = make_user(client, phone="9000000001", name="Other")
    assert client.post(f"/quotes/{meter['id']}/book", headers=other).status_code == 404


def test_stale_quote_cannot_be_booked(client, fake_providers, monkeypatch):
    h, _, _, routine = setup_routine(client)
    meter = next(q for q in _quotes(client, h, routine["id"]) if q["provider"] == "meter")
    real = booking_service.book_quote
    monkeypatch.setattr(
        "app.routers.bookings.book_quote",
        lambda db, p, u, q: real(db, p, u, q, now=datetime.now(timezone.utc) + timedelta(minutes=11)),
    )
    r = client.post(f"/quotes/{meter['id']}/book", headers=h)
    assert r.status_code == 409 and "10 minutes" in r.json()["detail"]


def test_mock_meter_books_with_demo_reference():
    from app.providers.mock import MockMeterProvider

    ref = MockMeterProvider().book(None)
    assert ref.startswith("DEMO-") and MockMeterProvider.is_mock
    assert Booking.__tablename__ == "bookings"
