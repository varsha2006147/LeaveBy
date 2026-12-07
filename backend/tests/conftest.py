"""Test setup: run the real app against a throwaway in-memory SQLite database.

dependency_overrides swaps get_db for a test version. This is the same
Depends() mechanism the app uses everywhere, which is why it's testable.
SQLite is fine for these API tests; MySQL-specific behaviour is checked by
running the app in Docker.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app


@pytest.fixture
def client():
    # StaticPool: every session shares ONE connection, so the in-memory DB
    # isn't lost between sessions.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def make_user(client, phone="9876543210", name="Varsha"):
    r = client.post("/users", json={"name": name, "phone": phone})
    assert r.status_code == 201, r.text
    return {"X-User-Id": str(r.json()["id"])}


def make_place(client, headers, label, lat, lng):
    r = client.post(
        "/places",
        headers=headers,
        json={"label": label, "address": f"{label} address", "lat": lat, "lng": lng},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]
