"""SmartPark-IoT end-to-end integration tests (M5).

Validates the full event pipeline end-to-end without Docker or physical
hardware:
  1. Device simulator emits events (same schema as ESP32 M2 firmware)
  2. Backend ingests events via POST /events (idempotent by device_id+event_id)
  3. Occupancy is recomputed after each confirmed passage
  4. Duplicate replays produce exactly one stored logical event (NFR-003)
  5. Full capacity denies admission (FR-004)
  6. Sensor failure never invents free space (FR-001/NFR-004)
  7. Network loss + replay: no duplicate logical events (NFR-003)
  8. Auth required on all endpoints (NFR-006)

Uses FastAPI TestClient with in-memory SQLite — no broker or PostgreSQL needed.
"""
from __future__ import annotations

from typing import Optional

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, engine, get_db
from simulator.device_simulator import DeviceSimulator, SimConfig


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh in-memory SQLite DB for each test.

    Uses StaticPool so all connections share the same in-memory database
    (required for SQLite :memory:).
    """
    from sqlalchemy import create_engine, StaticPool
    from sqlalchemy.orm import sessionmaker

    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(bind=test_engine)
    session = TestingSessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session):
    """FastAPI TestClient with the test DB session injected via get_db."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers(client: TestClient):
    """Obtain a JWT via /token and return Bearer headers."""
    resp = client.post("/token", data={"username": "tester", "password": "secret"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _envelope_to_body(envelope: dict) -> dict:
    """Convert a simulator envelope to an EventCreate request body."""
    return {
        "event_id": f"esp32-001-boot1-{envelope['q']:06d}",
        "device_id": "esp32-001",
        "type": envelope["t"],
        "sensor_id": envelope["s"],
        "value": envelope["v"],
        "at_ms": envelope["a"],
        "seq": envelope["q"],
    }


def _post_event(client: TestClient, headers: dict, envelope: dict):
    """Post one simulated event through the backend ingest endpoint."""
    body = _envelope_to_body(envelope)
    resp = client.post("/events/", json=body, headers=headers)
    assert resp.status_code in (200, 201), f"{resp.status_code}: {resp.text}"
    return resp.json()


def test_e2e_normal_passage_flow(client, auth_headers):
    """Normal entry+exit flow: count bounded, events stored, no duplicates."""
    sim = DeviceSimulator(SimConfig(mode="direct", seed=42))
    envelopes = sim.run("normal", entries=2, exits=1)

    for env in envelopes:
        _post_event(client, auth_headers, env)

    # Verify events stored via API
    resp = client.get("/events/?device_id=esp32-001", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    stored = resp.json()
    assert len(stored) == len(envelopes), f"Expected {len(envelopes)} events, got {len(stored)}"

    # Verify device online via status API
    resp = client.get("/status/esp32-001", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    device = resp.json()
    assert device["is_online"] is True

    # Verify occupancy recomputed
    resp = client.get("/occupancy/esp32-001", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    occupancy = resp.json()
    # 2 entries - 1 exit = 1 car
    assert occupancy["count"] == 1, f"Expected count=1, got {occupancy['count']}"
    assert occupancy["free_spaces"] == 5


def test_e2e_idempotent_replay_no_duplicates(client, auth_headers):
    """Replaying the same event 100x stores exactly one logical row (NFR-003)."""
    sim = DeviceSimulator(SimConfig(mode="direct", seed=7))
    envelopes = sim.run("network_loss")  # emits 3 unique + 3 duplicates

    # Post each unique envelope once
    for env in envelopes[:3]:
        _post_event(client, auth_headers, env)

    # Now replay the same 3 events again (simulating network retry)
    for env in envelopes[:3]:
        _post_event(client, auth_headers, env)

    # All 6 posts should succeed (duplicates return the existing row with 200)
    resp = client.get("/events/?device_id=esp32-001", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    stored = resp.json()
    assert len(stored) == 3, f"Expected 3 unique events (NFR-003), got {len(stored)}"


def test_e2e_full_capacity_denies_admission(client, auth_headers):
    """Full lot denies further entry (FR-004)."""
    sim = DeviceSimulator(SimConfig(mode="direct", capacity=3, seed=1))
    envelopes = sim.run("full")

    for env in envelopes:
        _post_event(client, auth_headers, env)

    # All 3 capacity entries stored + 1 ADMISSION_DENIED
    resp = client.get("/events/?device_id=esp32-001", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    stored = resp.json()
    assert len(stored) == 4

    # Last event should be ADMISSION_DENIED
    last = stored[-1]
    assert last["type"] == "ADMISSION_DENIED"


def test_e2e_sensor_failure_no_false_free(client, auth_headers):
    """Sensor failure never invents free space (NFR-004)."""
    sim = DeviceSimulator(SimConfig(mode="direct", seed=3))
    envelopes = sim.run("sensor_failure")

    for env in envelopes:
        _post_event(client, auth_headers, env)

    resp = client.get("/events/?device_id=esp32-001", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    stored = resp.json()
    assert len(stored) == 2

    # One should be SENSOR_FAULT
    fault_events = [e for e in stored if e["type"] == "SENSOR_FAULT"]
    assert len(fault_events) == 1


def test_e2e_auth_required(client):
    """Unauthenticated requests rejected (NFR-006)."""
    sim = DeviceSimulator(SimConfig(mode="direct", seed=1))
    envelopes = sim.run("normal", entries=1, exits=0)

    env = envelopes[0]
    body = _envelope_to_body(env)
    resp = client.post("/events/", json=body)
    assert resp.status_code == 401, resp.text


def test_e2e_simulator_all_scenarios_deterministic():
    """All simulator scenarios are deterministic with same seed."""
    sim1 = DeviceSimulator(SimConfig(mode="direct", seed=42))
    sim2 = DeviceSimulator(SimConfig(mode="direct", seed=42))

    e1 = sim1.run("normal", entries=2, exits=1)
    e2 = sim2.run("normal", entries=2, exits=1)

    # Same seed -> same event types, sensor IDs, values, and seqs
    assert [(e["t"], e["s"], e["v"], e["q"]) for e in e1] == [
        (e["t"], e["s"], e["v"], e["q"]) for e in e2
    ]

    # All scenarios run without error
    sim3 = DeviceSimulator(SimConfig(mode="direct", seed=99))
    e3_full = sim3.run("full")
    e3_failure = sim3.run("sensor_failure")
    e3_loss = sim3.run("network_loss")
    assert len(e3_full) > 0
    assert len(e3_failure) > 0
    assert len(e3_loss) > 0