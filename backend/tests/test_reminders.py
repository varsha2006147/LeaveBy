"""Stage 3: night check-ins, morning alerts, price logging, push subscriptions."""
from datetime import datetime

import pytest
from sqlalchemy import func, select

from app.db import get_db
from app.main import app
from app.models import Booking, CheckIn, PushSubscription, Quote
from app.routers.reminders import get_sender
from app.services.forecast import IST
from app.services.reminders import run_tick
from tests.test_api import setup_routine
from tests.test_stage2 import FlatMeter, PeakApp, fake_providers  # noqa: F401  (fixture)

PROVIDERS = [FlatMeter(), PeakApp()]  # ₹90 app fare before 08:00, meter ₹100 always (bookable)
MON_NIGHT = datetime(2026, 12, 7, 21, 0, tzinfo=IST)  # Monday 7 Dec 2026, 9 pm
TUE = lambda h, m: datetime(2026, 12, 8, h, m, tzinfo=IST)  # noqa: E731


class FakeSender:
    def __init__(self, alive=True):
        self.sent: list[dict] = []
        self.alive = alive

    def __call__(self, sub, payload):
        self.sent.append(payload)
        return self.alive


@pytest.fixture
def db(client):
    gen = app.dependency_overrides[get_db]()
    session = next(gen)
    yield session
    session.close()


@pytest.fixture
def world(client, db):
    """A user with a weekday 08:15 Home -> College routine and one subscribed phone."""
    h, _, _, routine = setup_routine(client)
    r = client.post("/push/subscriptions", headers=h, json={
        "endpoint": "https://push.example.com/abc", "keys": {"p256dh": "p" * 20, "auth": "a" * 10}})
    assert r.status_code == 201, r.text
    return h, routine


def tick(db, sender, now):
    return run_tick(db, PROVIDERS, sender, now=now)


# ---------- night check-in ----------
def test_night_checkin_sent_once_with_leave_by(client, db, world):
    h, routine = world
    s = FakeSender()
    assert tick(db, s, MON_NIGHT)["checkins"] == 1
    p = s.sent[0]
    assert p["type"] == "checkin" and p["title"] == "Going to College tomorrow?"
    assert "7:55" in p["body"] and "₹90" in p["body"]  # leave by 7:55, before the 08:00 surge
    assert [a["action"] for a in p["actions"]] == ["going", "skip"] and p["token"]
    assert tick(db, s, MON_NIGHT.replace(minute=1))["checkins"] == 0  # not twice
    ci = db.scalar(select(CheckIn))
    assert str(ci.day) == "2026-12-08" and ci.planned_leave_by.strftime("%H:%M") == "07:55"
    assert ci.checkin_token_hash and ci.checkin_token_hash != p["token"]  # only the hash is stored


def test_no_checkin_when_tomorrow_is_not_a_routine_day(client, db, world):
    s = FakeSender()
    friday = datetime(2026, 12, 11, 21, 0, tzinfo=IST)
    assert tick(db, s, friday)["checkins"] == 0 and not s.sent


def test_checkin_respects_users_time(client, db, world):
    h, _ = world
    assert client.patch("/me/reminders", headers=h, json={"checkin_time": "22:30"}).status_code == 200
    s = FakeSender()
    assert tick(db, s, MON_NIGHT)["checkins"] == 0
    assert tick(db, s, MON_NIGHT.replace(hour=22, minute=30))["checkins"] == 1


def test_skip_from_notification_button(client, db, world):
    s = FakeSender()
    tick(db, s, MON_NIGHT)
    token = s.sent[0]["token"]
    r = client.post("/notifications/action", json={"token": token, "action": "skip"})
    assert r.status_code == 200 and "no College reminder" in r.json()["message"]
    assert client.post("/notifications/action", json={"token": token, "action": "skip"}).status_code == 404  # one use
    # Skipped: no price logging, no morning alert
    out = tick(db, s, TUE(7, 45))
    assert out["morning"] == 0 and out["price_logs"] == 0


# ---------- morning ----------
def test_morning_alert_preloads_fares_and_books_in_one_tap(client, db, world, fake_providers):
    s = FakeSender()
    tick(db, s, MON_NIGHT)
    client.post("/notifications/action", json={"token": s.sent[0]["token"], "action": "going"})
    assert tick(db, s, TUE(7, 44))["morning"] == 0  # leave-by 07:55, remind 10 min before = 07:45
    out = tick(db, s, TUE(7, 45))
    assert out["morning"] == 1 and out["price_logs"] == 1
    p = s.sent[-1]
    assert p["type"] == "morning" and p["title"] == "Leave by 7:55"
    assert p["actions"] == [{"action": "book", "title": "Book ₹100"}]
    assert tick(db, s, TUE(7, 46))["morning"] == 0  # once

    r = client.post("/notifications/action", json={"token": p["token"], "action": "book"})
    assert r.status_code == 200, r.text
    assert r.json()["booking"]["reference"] == "DEMO-TEST"
    assert db.scalar(select(func.count(Booking.id))) == 1
    assert client.post("/notifications/action", json={"token": p["token"], "action": "book"}).status_code == 404


def test_morning_alert_even_without_night_answer(client, db, world):
    s = FakeSender()
    assert tick(db, s, TUE(7, 45))["morning"] == 1  # plans the day itself, 90 min ahead
    assert s.sent[-1]["title"] == "Leave by 7:55"


def test_changed_time_for_one_day(client, db, world):
    h, routine = world
    r = client.put(f"/checkins/{routine['id']}/2026-12-08", headers=h, json={"status": "going", "departure_time": "09:00"})
    if r.status_code == 422:  # the test date is in the past on the real clock: plan directly instead
        ci = CheckIn(user_id=int(h["X-User-Id"]), routine_id=routine["id"], day=TUE(0, 0).date(), status="going",
                     departure_time=TUE(9, 0).time())
        db.add(ci)
        db.commit()
    s = FakeSender()
    assert tick(db, s, TUE(7, 45))["morning"] == 0  # 08:15 plan no longer applies
    assert tick(db, s, TUE(8, 50))["morning"] == 1  # 09:00, all prices ≥ 08:00 are ₹100 → leave at 09:00, alert 08:50
    assert s.sent[-1]["title"] == "Leave by 9:00"


def test_price_logging_every_5_minutes_in_window(client, db, world):
    s = FakeSender()
    logged = sum(tick(db, s, TUE(7 + (45 + m) // 60, (45 + m) % 60))["price_logs"] for m in range(0, 61))
    assert logged == 13  # 07:45 ... 08:45
    assert db.scalar(select(func.count(Quote.id))) >= 26  # 2 providers each time (+ the morning pre-load)


# ---------- settings & subscriptions ----------
def test_settings_and_devices(client, world):
    h, _ = world
    r = client.get("/me/reminders", headers=h).json()
    assert r == {"checkin_time": "21:00:00", "remind_minutes": 10, "devices": 1}
    assert client.patch("/me/reminders", headers=h, json={"remind_minutes": 90}).status_code == 422
    r = client.delete("/push/subscriptions", headers=h, params={"endpoint": "https://push.example.com/abc"})
    assert r.status_code == 204 and client.get("/me/reminders", headers=h).json()["devices"] == 0


def test_push_test_and_dead_subscription_cleanup(client, db, world):
    h, _ = world
    dead = FakeSender(alive=False)
    app.dependency_overrides[get_sender] = lambda: dead
    try:
        r = client.post("/push/test", headers=h)
        assert r.status_code == 409  # the only device was gone
        assert dead.sent and db.scalar(select(func.count(PushSubscription.id))) == 0
    finally:
        app.dependency_overrides.pop(get_sender, None)


def test_subscription_requires_https_endpoint(client, world):
    h, _ = world
    r = client.post("/push/subscriptions", headers=h, json={"endpoint": "http://evil", "keys": {"p256dh": "x", "auth": "y"}})
    assert r.status_code == 422


def test_public_key_needs_configuration(client):
    assert client.get("/push/public-key").status_code in (200, 503)
