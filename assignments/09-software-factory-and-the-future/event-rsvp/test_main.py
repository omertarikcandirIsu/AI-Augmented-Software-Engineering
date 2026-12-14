import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["EVENT_RSVP_DB"] = str(Path(tempfile.gettempdir()) / "test_event_rsvp.db")

import main  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_db():
    db_file = Path(os.environ["EVENT_RSVP_DB"])
    if db_file.exists():
        db_file.unlink()
    main.DB_PATH = db_file
    main.init_db()
    yield


client = TestClient(app)


def test_event_crud_lifecycle():
    created = client.post(
        "/api/events",
        json={
            "title": "AI Engineering Meetup",
            "description": "Talks on agents",
            "event_date": "2026-12-20 18:00",
            "location": "Istanbul",
            "capacity": 2,
        },
    )
    assert created.status_code == 201
    ev = created.json()
    assert ev["yes_count"] == 0
    assert ev["is_full"] is False

    listed = client.get("/api/events")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    updated = client.put(
        f"/api/events/{ev['id']}",
        json={
            "title": "AI Engineering Meetup v2",
            "description": "Updated",
            "event_date": "2026-12-21 19:00",
            "location": "Ankara",
            "capacity": 3,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "AI Engineering Meetup v2"

    deleted = client.delete(f"/api/events/{ev['id']}")
    assert deleted.status_code == 200
    assert client.get(f"/api/events/{ev['id']}").status_code == 404


def test_rsvp_capacity_enforcement_and_updates():
    ev = client.post(
        "/api/events",
        json={
            "title": "Workshop",
            "description": "",
            "event_date": "2026-12-22 14:00",
            "location": "Room 101",
            "capacity": 1,
        },
    ).json()

    r1 = client.post(
        f"/api/events/{ev['id']}/rsvp",
        json={"name": "Alice", "email": "alice@example.com", "status": "yes"},
    )
    assert r1.status_code == 201
    assert r1.json()["yes_count"] == 1
    assert r1.json()["is_full"] is True

    # Second 'yes' RSVP must be blocked with 'Event full'
    r2 = client.post(
        f"/api/events/{ev['id']}/rsvp",
        json={"name": "Bob", "email": "bob@example.com", "status": "yes"},
    )
    assert r2.status_code == 409
    assert r2.json()["detail"] == "Event full"

    # 'no' RSVP is still allowed even when full
    r3 = client.post(
        f"/api/events/{ev['id']}/rsvp",
        json={"name": "Bob", "email": "bob@example.com", "status": "no"},
    )
    assert r3.status_code == 201
    assert r3.json()["yes_count"] == 1

    # Lowering capacity below current yes_count is rejected
    bad_update = client.put(
        f"/api/events/{ev['id']}",
        json={
            "title": "Workshop",
            "description": "",
            "event_date": "2026-12-22 14:00",
            "location": "Room 101",
            "capacity": 0,
        },
    )
    assert bad_update.status_code == 422


def test_rsvp_email_validation():
    ev = client.post(
        "/api/events",
        json={
            "title": "Demo",
            "description": "",
            "event_date": "2026-12-23 10:00",
            "location": "Online",
            "capacity": 5,
        },
    ).json()

    bad = client.post(
        f"/api/events/{ev['id']}/rsvp",
        json={"name": "Charlie", "email": "not-an-email", "status": "yes"},
    )
    assert bad.status_code == 422
