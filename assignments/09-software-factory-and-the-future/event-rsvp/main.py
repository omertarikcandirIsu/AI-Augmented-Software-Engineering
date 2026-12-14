"""Event RSVP — Week 9 Software Factory application."""
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

DB_PATH = Path(os.environ.get("EVENT_RSVP_DB", Path(__file__).parent / "events.db"))
STATIC_DIR = Path(__file__).parent / "static"

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

app = FastAPI(title="Event RSVP")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with closing(get_db()) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                event_date  TEXT NOT NULL,
                location    TEXT NOT NULL,
                capacity    INTEGER NOT NULL CHECK (capacity >= 1)
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS rsvps (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
                name     TEXT NOT NULL,
                email    TEXT NOT NULL,
                status   TEXT NOT NULL CHECK (status IN ('yes', 'no')),
                UNIQUE(event_id, email)
            )"""
        )
        conn.commit()


init_db()


class EventIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    description: str = Field("", max_length=1000)
    event_date: str = Field(..., min_length=1, max_length=64)
    location: str = Field(..., min_length=1, max_length=160)
    capacity: int = Field(..., ge=1, le=10000)


class RsvpIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., min_length=3, max_length=160)
    status: Literal["yes", "no"]

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_RE.match(cleaned):
            raise ValueError("Invalid email address")
        return cleaned


def _event_with_counts(conn: sqlite3.Connection, event_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
    if row is None:
        return None
    yes_count = conn.execute(
        "SELECT COUNT(*) AS n FROM rsvps WHERE event_id = ? AND status = 'yes'",
        (event_id,),
    ).fetchone()["n"]
    rsvps = conn.execute(
        "SELECT id, name, email, status FROM rsvps WHERE event_id = ? ORDER BY id DESC",
        (event_id,),
    ).fetchall()
    data = dict(row)
    data["yes_count"] = yes_count
    data["is_full"] = yes_count >= data["capacity"]
    data["rsvps"] = [dict(r) for r in rsvps]
    return data


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/events")
def list_events():
    with closing(get_db()) as conn:
        rows = conn.execute(
            """SELECT e.*,
                      COALESCE(SUM(CASE WHEN r.status = 'yes' THEN 1 ELSE 0 END), 0) AS yes_count
               FROM events e
               LEFT JOIN rsvps r ON r.event_id = e.id
               GROUP BY e.id
               ORDER BY e.event_date ASC, e.id DESC"""
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["is_full"] = item["yes_count"] >= item["capacity"]
        result.append(item)
    return result


@app.post("/api/events", status_code=201)
def create_event(body: EventIn):
    with closing(get_db()) as conn:
        cur = conn.execute(
            """INSERT INTO events (title, description, event_date, location, capacity)
               VALUES (?, ?, ?, ?, ?)""",
            (
                body.title.strip(),
                body.description.strip(),
                body.event_date.strip(),
                body.location.strip(),
                body.capacity,
            ),
        )
        conn.commit()
        return _event_with_counts(conn, cur.lastrowid)


@app.get("/api/events/{event_id}")
def get_event(event_id: int):
    with closing(get_db()) as conn:
        event = _event_with_counts(conn, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@app.put("/api/events/{event_id}")
def update_event(event_id: int, body: EventIn):
    with closing(get_db()) as conn:
        existing = conn.execute("SELECT id FROM events WHERE id = ?", (event_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Event not found")
        yes_count = conn.execute(
            "SELECT COUNT(*) AS n FROM rsvps WHERE event_id = ? AND status = 'yes'",
            (event_id,),
        ).fetchone()["n"]
        if body.capacity < yes_count:
            raise HTTPException(
                status_code=409,
                detail=f"Capacity cannot be less than current yes RSVPs ({yes_count})",
            )
        conn.execute(
            """UPDATE events
               SET title = ?, description = ?, event_date = ?, location = ?, capacity = ?
               WHERE id = ?""",
            (
                body.title.strip(),
                body.description.strip(),
                body.event_date.strip(),
                body.location.strip(),
                body.capacity,
                event_id,
            ),
        )
        conn.commit()
        return _event_with_counts(conn, event_id)


@app.delete("/api/events/{event_id}")
def delete_event(event_id: int):
    with closing(get_db()) as conn:
        cur = conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
        conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Event not found")
    return {"ok": True}


@app.post("/api/events/{event_id}/rsvp", status_code=201)
def submit_rsvp(event_id: int, body: RsvpIn):
    with closing(get_db()) as conn:
        conn.execute("BEGIN IMMEDIATE")
        event = conn.execute("SELECT capacity FROM events WHERE id = ?", (event_id,)).fetchone()
        if event is None:
            conn.rollback()
            raise HTTPException(status_code=404, detail="Event not found")

        existing = conn.execute(
            "SELECT id, status FROM rsvps WHERE event_id = ? AND email = ?",
            (event_id, body.email),
        ).fetchone()

        if body.status == "yes" and (existing is None or existing["status"] != "yes"):
            yes_count = conn.execute(
                "SELECT COUNT(*) AS n FROM rsvps WHERE event_id = ? AND status = 'yes'",
                (event_id,),
            ).fetchone()["n"]
            if yes_count >= event["capacity"]:
                conn.rollback()
                raise HTTPException(status_code=409, detail="Event full")

        if existing is not None:
            conn.execute(
                "UPDATE rsvps SET name = ?, status = ? WHERE id = ?",
                (body.name.strip(), body.status, existing["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO rsvps (event_id, name, email, status) VALUES (?, ?, ?, ?)",
                (event_id, body.name.strip(), body.email, body.status),
            )
        conn.commit()
        return _event_with_counts(conn, event_id)
