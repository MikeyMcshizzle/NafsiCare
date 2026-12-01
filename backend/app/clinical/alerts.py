"""Reminders, silent escalation and the end-of-day summary.

tick() works out what is due from what is in the database, so it is safe to run again and
after a restart: an alert is never created twice. Alerts carry flag numbers only.
Nothing here sends anything to a phone.
"""

import json
import logging
from datetime import datetime, timedelta, timezone

from app.auth.store import connect, now
from app.clinical.flags import FLAG_SELECT, add_event

REMIND_EVERY = 60  # seconds
REMINDERS = 3
ESCALATE_AFTER = REMIND_EVERY * (REMINDERS + 1)
SILENT = "No response after three reminder intervals."
NAIROBI = timezone(timedelta(hours=3))  # Kenya has no daylight saving time.
DEFAULT_END = "17:00"

SCHEMA = """
CREATE TABLE IF NOT EXISTS work_hours (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    end_time TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient_id INTEGER NOT NULL REFERENCES users(id),
    kind TEXT NOT NULL CHECK (kind IN ('needs_response', 'reminder', 'escalated',
        'escalation_failed', 'daily_summary')),
    flag_ids TEXT NOT NULL,
    once_key TEXT NOT NULL UNIQUE,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS alerts_recipient ON alerts (recipient_id);
-- Which "ignored" log entries have already appeared in a summary.
CREATE TABLE IF NOT EXISTS summary_items (
    event_id INTEGER PRIMARY KEY REFERENCES flag_events(id),
    alert_id INTEGER NOT NULL REFERENCES alerts(id)
);
"""

log = logging.getLogger(__name__)


def _alert(db, recipient: int, kind: str, flag_ids: list[int], key: str, at: float) -> int | None:
    """Save an alert once. Return its id, or None if it already existed."""
    rows = db.execute(
        "INSERT INTO alerts (recipient_id, kind, flag_ids, once_key, created_at) "
        "VALUES (?, ?, ?, ?, ?) ON CONFLICT (once_key) DO NOTHING RETURNING id",
        (recipient, kind, json.dumps(flag_ids), key, at),
    ).fetchall()
    return rows[0]["id"] if rows else None


def _unresolved(db) -> list:
    return db.execute(FLAG_SELECT + "WHERE status != 'closed' ORDER BY id").fetchall()


def _last_event(db, flag_id: int):
    return db.execute(
        "SELECT id, created_at FROM flag_events WHERE flag_id = ? ORDER BY id DESC LIMIT 1",
        (flag_id,),
    ).fetchone()


def _flag_alerts(db, at: float) -> None:
    for flag in _unresolved(db):
        if flag["status"] != "open":
            continue
        start = _last_event(db, flag["id"])  # When it was raised or reopened.
        waited = at - start["created_at"]
        owner = flag["clinician_id"]
        if waited >= ESCALATE_AFTER:
            outcome = "escalated" if flag["boss_id"] else "escalation_failed"
            add_event(
                db, flag["id"], owner, outcome, detail=SILENT, supervisor_id=flag["boss_id"]
            )
            continue
        _alert(db, owner, "needs_response", [flag["id"]], f"needs:{start['id']}", at)
        for number in range(1, REMINDERS + 1):
            if waited >= REMIND_EVERY * number:
                key = f"reminder:{start['id']}:{number}"
                _alert(db, owner, "reminder", [flag["id"]], key, at)

    # Read again: some flags may have just escalated.
    for flag in _unresolved(db):
        event = _last_event(db, flag["id"])["id"]
        if flag["status"] == "escalated":
            key = f"escalated:{event}:{flag['boss_id']}"
            _alert(db, flag["boss_id"], "escalated", [flag["id"]], key, at)
        elif flag["status"] == "escalation_failed":
            key = f"failed:{event}"
            _alert(db, flag["clinician_id"], "escalation_failed", [flag["id"]], key, at)


def _latest_end(end_time: str, at: float) -> datetime:
    """The most recent end of working day at or before this moment."""
    local = datetime.fromtimestamp(at, NAIROBI)
    hour, minute = map(int, end_time.split(":"))
    end = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return end if end <= local else end - timedelta(days=1)


def _daily_summaries(db, at: float) -> None:
    waiting = db.execute(
        "SELECT flag_events.id, flag_events.flag_id, flag_events.actor_id, "
        "flag_events.created_at, COALESCE(work_hours.end_time, ?) AS end_time "
        "FROM flag_events LEFT JOIN work_hours ON work_hours.user_id = flag_events.actor_id "
        "WHERE event = 'ignored' AND flag_events.id NOT IN (SELECT event_id FROM summary_items) "
        "ORDER BY flag_events.id",
        (DEFAULT_END,),
    ).fetchall()
    due: dict[tuple, list] = {}
    for item in waiting:
        end = _latest_end(item["end_time"], at)
        if item["created_at"] <= end.timestamp():
            due.setdefault((item["actor_id"], end.date().isoformat()), []).append(item)
    for (clinician, day), items in due.items():
        flag_ids = sorted({item["flag_id"] for item in items})
        alert = _alert(db, clinician, "daily_summary", flag_ids, f"daily:{clinician}:{day}", at)
        if alert:  # Otherwise today's summary has gone; these wait for the next one.
            db.executemany(
                "INSERT INTO summary_items (event_id, alert_id) VALUES (?, ?)",
                [(item["id"], alert) for item in items],
            )


def tick(at: float | None = None) -> None:
    at = now() if at is None else at
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        _flag_alerts(db, at)
        _daily_summaries(db, at)


def safe_tick() -> None:
    """For use after a request and by the timer: a failure here must not stop either."""
    try:
        tick()
    except Exception as error:  # Only the type is logged, never record contents.
        log.error("Alert processing failed: %s", type(error).__name__)


def end_time(user_id: int) -> str:
    with connect() as db:
        row = db.execute(
            "SELECT end_time FROM work_hours WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row["end_time"] if row else DEFAULT_END


def set_end_time(user_id: int, value: str) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO work_hours (user_id, end_time) VALUES (?, ?) "
            "ON CONFLICT (user_id) DO UPDATE SET end_time = excluded.end_time",
            (user_id, value),
        )


def list_alerts(user_id: int, limit: int, offset: int) -> list:
    with connect() as db:
        return db.execute(
            "SELECT * FROM alerts WHERE recipient_id = ? ORDER BY id DESC LIMIT ? OFFSET ?",
            (user_id, limit, offset),
        ).fetchall()
