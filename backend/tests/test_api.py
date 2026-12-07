from datetime import datetime, timezone

from app.providers.base import Location
from app.providers.mock import MockSurgeProvider, road_distance_km
from tests.conftest import make_place, make_user

# Two real-ish Bengaluru points, roughly 8 km apart.
HOME = (12.9716, 77.5946)
COLLEGE = (13.1166, 77.6346)


def setup_routine(client):
    h = make_user(client)
    home = make_place(client, h, "Home", *HOME)
    college = make_place(client, h, "College", *COLLEGE)
    r = client.post(
        "/routines",
        headers=h,
        json={
            "name": "College commute",
            "origin_place_id": home,
            "destination_place_id": college,
            "departure_time": "08:15",
            "days": ["mon", "tue", "wed", "thu", "fri"],
        },
    )
    assert r.status_code == 201, r.text
    return h, home, college, r.json()


# ---------- happy paths ----------
def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_and_list_routine(client):
    h, _, _, routine = setup_routine(client)
    assert routine["days"] == ["mon", "tue", "wed", "thu", "fri"]
    assert routine["origin"]["label"] == "Home"
    listed = client.get("/routines", headers=h).json()
    assert [r["id"] for r in listed] == [routine["id"]]


def test_patch_only_changes_sent_fields(client):
    h, _, _, routine = setup_routine(client)
    r = client.patch(f"/routines/{routine['id']}", headers=h, json={"departure_time": "08:05"})
    assert r.status_code == 200
    body = r.json()
    assert body["departure_time"] == "08:05:00"
    assert body["name"] == "College commute"  # untouched


def test_quotes_are_sorted_and_logged(client):
    h, _, _, routine = setup_routine(client)
    quotes = client.post(f"/routines/{routine['id']}/quotes", headers=h).json()
    assert len(quotes) == 3  # 1 from mock_meter + 2 from mock_surge
    prices = [float(q["price"]) for q in quotes]
    assert prices == sorted(prices)
    assert any(q["bookable"] for q in quotes)

    history = client.get(f"/routines/{routine['id']}/quotes/history", headers=h).json()
    assert len(history) == 3


# ---------- validation ----------
def test_rejects_bad_days(client):
    h = make_user(client)
    a = make_place(client, h, "A", *HOME)
    b = make_place(client, h, "B", *COLLEGE)
    r = client.post(
        "/routines",
        headers=h,
        json={"name": "x", "origin_place_id": a, "destination_place_id": b,
              "departure_time": "08:00", "days": ["funday"]},
    )
    assert r.status_code == 422


def test_rejects_same_origin_and_destination(client):
    h = make_user(client)
    a = make_place(client, h, "A", *HOME)
    r = client.post(
        "/routines",
        headers=h,
        json={"name": "x", "origin_place_id": a, "destination_place_id": a,
              "departure_time": "08:00", "days": ["mon"]},
    )
    assert r.status_code == 422


def test_cannot_delete_place_used_by_routine(client):
    h, home, _, _ = setup_routine(client)
    assert client.delete(f"/places/{home}", headers=h).status_code == 409


def test_duplicate_phone_rejected(client):
    make_user(client)
    r = client.post("/users", json={"name": "Someone", "phone": "9876543210"})
    assert r.status_code == 409


# ---------- security: ownership (IDOR) ----------
def test_other_user_cannot_see_or_touch_my_data(client):
    h, home, _, routine = setup_routine(client)
    attacker = make_user(client, phone="9000000000", name="Attacker")

    assert client.get(f"/routines/{routine['id']}", headers=attacker).status_code == 404
    assert client.get(f"/places/{home}", headers=attacker).status_code == 404
    assert client.delete(f"/routines/{routine['id']}", headers=attacker).status_code == 404
    assert client.post(f"/routines/{routine['id']}/quotes", headers=attacker).status_code == 404
    assert client.get("/routines", headers=attacker).json() == []


def test_cannot_build_routine_on_someone_elses_place(client):
    _, victim_home, _, _ = setup_routine(client)
    attacker = make_user(client, phone="9000000000", name="Attacker")
    mine = make_place(client, attacker, "Mine", *COLLEGE)
    r = client.post(
        "/routines",
        headers=attacker,
        json={"name": "x", "origin_place_id": victim_home, "destination_place_id": mine,
              "departure_time": "08:00", "days": ["mon"]},
    )
    assert r.status_code == 404


def test_missing_or_unknown_user_header(client):
    assert client.get("/routines").status_code == 422  # header missing
    assert client.get("/routines", headers={"X-User-Id": "999"}).status_code == 401


# ---------- mock provider behaviour ----------
def test_distance_is_reasonable():
    km = road_distance_km(Location(*HOME), Location(*COLLEGE))
    assert 15 < km < 25  # ~16 km straight line * 1.3 road factor


def test_leaving_later_in_morning_peak_costs_more():
    """The whole point of the app: 08:20 should be pricier than 08:10."""
    p = MockSurgeProvider()
    early = p.surge_multiplier(datetime(2026, 11, 2, 8, 10))
    late = p.surge_multiplier(datetime(2026, 11, 2, 8, 20))
    off_peak = p.surge_multiplier(datetime(2026, 11, 2, 14, 0))
    assert off_peak == 1.0
    assert late > early > 1.0


def test_same_minute_same_price():
    p = MockSurgeProvider()
    at = datetime(2026, 11, 2, 3, 0, tzinfo=timezone.utc)
    a = p.get_quotes(Location(*HOME), Location(*COLLEGE), at)
    b = p.get_quotes(Location(*HOME), Location(*COLLEGE), at)
    assert a == b
