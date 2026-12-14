# Week 9 — The Software Factory: Writeup

## 1. Prompt(s) & Iterations
- **Initial Prompt:** Used [`starter/PROMPT.md`](../starter/PROMPT.md) specifying `Event` and `RSVP` entities, full Event CRUD, `yes`/`no` RSVP with capacity enforcement (`"Event full"`), live `yes` count, validation, persistent storage, and local-run instructions.
- **Iterations:** 2 iterations:
  1. Generated the FastAPI + SQLite backend (`main.py`), responsive frontend (`static/index.html`), and `README.md`.
  2. Evaluated edge cases (concurrent RSVP capacity race, duplicate email RSVPs, and reducing event capacity below existing `yes` RSVPs) and refined both backend logic and `test_main.py`.

## 2. Issues Found & Fixed (2+)

1. **Non-atomic capacity check on `POST /api/events/{id}/rsvp` (Fixed by hand):**
   - *Issue:* A naive `SELECT COUNT(*)` followed by `INSERT` in default autocommit/deferred mode allows two concurrent `yes` requests to both read `yes_count = capacity - 1` and overbook the event.
   - *Fix:* Wrapped the capacity check and insert/update in `BEGIN IMMEDIATE` in `main.py` so SQLite serializes concurrent writers and guarantees `"Event full"` (`HTTP 409`) is strictly enforced.

2. **Duplicate email RSVPs & capacity reduction below current `yes` count (Fixed by hand):**
   - *Issue:* Submitting a second RSVP with the same email created duplicate attendee rows, and `PUT /api/events/{id}` allowed lowering `capacity` below existing `yes_count`.
   - *Fix:* Added `UNIQUE(event_id, email)` in `rsvps` so repeat RSVPs update the existing attendee's status cleanly (re-checking capacity only when switching from `no` to `yes`), and added a `409` guard in `PUT /api/events/{id}` when `body.capacity < yes_count`.

3. **Safe DOM rendering in `static/index.html` (Verified):**
   - Ensured all user-supplied event titles, descriptions, and attendee names are rendered with `textContent` rather than `innerHTML` to prevent stored XSS.

## 3. What I Learned
Generating an application from a structured spec takes minutes compared to writing boilerplate CRUD, SQLite schemas, and HTML/CSS by hand, shifting the engineer's main value to reviewing edge cases, concurrency, and data integrity. However, generated code often looks complete on the happy path while hiding subtle flaws like race conditions or missing invariant checks. If this app had to *improve itself* with minimal human input, the first thing to break would be silent regressions in business invariants (such as overbooking capacity or breaking database migrations). To prevent that, I would add a mandatory deterministic CI guardrail—an automated `pytest` invariant suite plus schema-migration checks—that blocks any self-generated change unless all tests pass.
