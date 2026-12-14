# Event RSVP

Full-stack **Event RSVP** web application built for Week 9 (The Software Factory).

## Prerequisites
- Python 3.11+

## Install & Run Locally
```bash
cd assignments/09-software-factory-and-the-future/event-rsvp
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```
Open `http://127.0.0.1:8000` in your browser (API docs at `http://127.0.0.1:8000/docs`).

## Environment Variables
- `EVENT_RSVP_DB` *(optional)*: Path to the SQLite database file (defaults to `events.db` in `event-rsvp/`).

## Tests
```bash
pytest -v
```
