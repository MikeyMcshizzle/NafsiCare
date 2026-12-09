"""The clinician's diary: appointments, with a history that is never rewritten.

An appointment is booked once (`appointments`) and everything that happens to it afterwards,
a move, a cancellation, "attended", is a new row in `appointment_events`. The current state is
the latest event. Neither table can be changed or deleted; the database enforces that.

Rules, all checked inside one transaction so two requests cannot both book the same slot:
- The same patient cannot have two overlapping appointments.
- The same clinician cannot either, unless the appointment is marked as a group session with a
  short explanation.
- "Attended" and "no-show" need the start time to have passed. Fixing one of them later needs
  a reason. A cancelled appointment stays cancelled; book a new one instead.
"""

import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from app import audit
from app.auth.store import connect, now

NAIROBI = timezone(timedelta(hours=3))  # Kenya has no daylight saving time, so a week is 7*24h.
WEEK = 7 * 24 * 3600
LATEST_BACK = 30 * 24 * 3600  # Catching up on recent sessions is fine; years back is a typo.
FURTHEST_AHEAD = 366 * 24 * 3600

SCHEMA = """
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    clinician_id INTEGER NOT NULL REFERENCES users(id),
    series_id TEXT,
    kind TEXT NOT NULL CHECK (kind IN ('first', 'follow_up')),
    is_group INTEGER NOT NULL CHECK (is_group IN (0, 1)),
    group_note TEXT,
    created_at REAL NOT NULL,
    CHECK (is_group = 0 OR length(trim(COALESCE(group_note, ''))) >= 5),
    CHECK (is_group = 1 OR group_note IS NULL)
);
CREATE INDEX IF NOT EXISTS appointments_owner ON appointments (clinician_id);
CREATE INDEX IF NOT EXISTS appointments_patient ON appointments (patient_id);
CREATE TABLE IF NOT EXISTS appointment_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER NOT NULL REFERENCES appointments(id),
    event TEXT NOT NULL CHECK (event IN ('scheduled', 'moved', 'attended', 'cancelled', 'no_show')),
    starts_at REAL NOT NULL,
    ends_at REAL NOT NULL CHECK (ends_at > starts_at),
    reason TEXT,
    actor_id INTEGER NOT NULL REFERENCES users(id),
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS appointment_events_by_appointment
    ON appointment_events (appointment_id, id);
CREATE TRIGGER IF NOT EXISTS appointments_no_update BEFORE UPDATE ON appointments
BEGIN SELECT RAISE(ABORT, 'appointments cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS appointments_no_delete BEFORE DELETE ON appointments
BEGIN SELECT RAISE(ABORT, 'appointments cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS appointments_no_replace BEFORE INSERT ON appointments
WHEN EXISTS (SELECT 1 FROM appointments WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'appointments cannot be replaced'); END;
CREATE TRIGGER IF NOT EXISTS appointment_events_no_update BEFORE UPDATE ON appointment_events
BEGIN SELECT RAISE(ABORT, 'appointment history cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS appointment_events_no_delete BEFORE DELETE ON appointment_events
BEGIN SELECT RAISE(ABORT, 'appointment history cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS appointment_events_no_replace BEFORE INSERT ON appointment_events
WHEN EXISTS (SELECT 1 FROM appointment_events WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'appointment history cannot be replaced'); END;
"""

# An appointment with its latest event. Ownership is part of every query that uses this.
SELECT = """
SELECT appointments.*, patients.full_name AS patient_name,
    latest.event AS last_event, latest.starts_at, latest.ends_at,
    latest.reason AS last_reason, latest.created_at AS last_at
FROM appointments
JOIN patients ON patients.id = appointments.patient_id
JOIN appointment_events AS latest ON latest.id = (
    SELECT MAX(id) FROM appointment_events WHERE appointment_id = appointments.id)
"""
# Active means not cancelled and not a no-show. These slots count when looking for overlaps.
CLASH = (
    SELECT.replace("SELECT appointments.*", "SELECT appointments.id, latest.starts_at")
    + "WHERE latest.event IN ('scheduled', 'moved', 'attended') "
    "AND latest.starts_at < ? AND latest.ends_at > ? AND appointments.id != ? "
)


class Clash(Exception):
    def __init__(self, who: str, at: float):
        self.who, self.at = who, at  # who: "clinician" or "patient"


class OutOfRange(Exception):
    pass


class BadChange(Exception):
    """The change is not allowed from the appointment's current state. Message is for the user."""


class ReasonNeeded(Exception):
    pass


def status_of(row) -> str:
    return "scheduled" if row["last_event"] in ("scheduled", "moved") else row["last_event"]


def local(at: float) -> str:
    return datetime.fromtimestamp(at, NAIROBI).strftime("%H:%M on %a %d %b")


def _check_window(start: float) -> None:
    current = now()
    if not (current - LATEST_BACK <= start <= current + FURTHEST_AHEAD):
        raise OutOfRange


def _check_clashes(db, clinician_id, patient_id, start, end, is_group, ignore=None) -> None:
    """Raise Clash if this slot overlaps something already booked."""
    args = (end, start, ignore or 0)
    same_patient = db.execute(
        CLASH + "AND appointments.patient_id = ? LIMIT 1", (*args, patient_id)
    ).fetchone()
    if same_patient:
        raise Clash("patient", same_patient["starts_at"])
    if not is_group:
        other = db.execute(
            CLASH + "AND appointments.clinician_id = ? LIMIT 1", (*args, clinician_id)
        ).fetchone()
        if other:
            raise Clash("clinician", other["starts_at"])


def _add_event(db, appointment_id, event, start, end, actor_id, reason=None) -> None:
    db.execute(
        "INSERT INTO appointment_events (appointment_id, event, starts_at, ends_at, reason, actor_id, "
        "created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (appointment_id, event, start, end, reason, actor_id, now()),
    )


def create(
    clinician_id: int,
    patient_id: int,
    starts_at: float,
    minutes: int,
    kind: str,
    is_group: bool,
    group_note: str | None,
    repeat_weeks: int,
) -> list[sqlite3.Row] | None:
    """Book one appointment, or one a week for `repeat_weeks` weeks. All or nothing.

    None means this clinician has no such patient. Raises Clash or OutOfRange.
    """
    series = secrets.token_hex(8) if repeat_weeks > 1 else None
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute(
            "SELECT 1 FROM patients WHERE id = ? AND clinician_id = ?", (patient_id, clinician_id)
        ).fetchone():
            return None
        ids = []
        for week in range(repeat_weeks):
            start = starts_at + week * WEEK
            end = start + minutes * 60
            _check_window(start)
            _check_clashes(db, clinician_id, patient_id, start, end, is_group)
            appointment = db.execute(
                "INSERT INTO appointments (patient_id, clinician_id, series_id, kind, is_group, "
                "group_note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
                (patient_id, clinician_id, series, kind, int(is_group), group_note, now()),
            ).fetchall()[0]["id"]
            _add_event(db, appointment, "scheduled", start, end, clinician_id)
            audit.record(db, clinician_id, "appointment_created", "appointment", appointment, patient_id)
            ids.append(appointment)
        return [db.execute(SELECT + "WHERE appointments.id = ?", (i,)).fetchone() for i in ids]


def get(clinician_id: int, appointment_id: int) -> sqlite3.Row | None:
    with connect() as db:
        return db.execute(
            SELECT + "WHERE appointments.id = ? AND appointments.clinician_id = ?",
            (appointment_id, clinician_id),
        ).fetchone()


def change(
    clinician_id: int, appointment_id: int, event: str, starts_at: float | None, reason: str | None
) -> sqlite3.Row | None:
    """Add one event. None means this clinician has no such appointment."""
    query = SELECT + "WHERE appointments.id = ? AND appointments.clinician_id = ?"
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(query, (appointment_id, clinician_id)).fetchone()
        if not row:
            return None
        status = status_of(row)
        start, end = row["starts_at"], row["ends_at"]
        reason = (reason or "").strip() or None
        correction = False
        if event == "moved":
            if status != "scheduled":
                raise BadChange("Only a scheduled appointment can be moved.")
            start = starts_at
            end = start + (row["ends_at"] - row["starts_at"])
            _check_window(start)
            _check_clashes(db, clinician_id, row["patient_id"], start, end, bool(row["is_group"]), appointment_id)
        elif event == "cancelled":
            if status == "cancelled":
                raise BadChange("This appointment is already cancelled.")
            correction = status != "scheduled"
        else:  # attended or no_show
            if status == "cancelled":
                raise BadChange("A cancelled appointment cannot be marked. Book a new one.")
            if status == event:
                raise BadChange("It is already marked that way.")
            if status == "scheduled":
                if row["starts_at"] > now():
                    raise BadChange("This appointment has not started yet.")
            else:
                correction = True
        if correction and not reason:
            raise ReasonNeeded
        _add_event(db, appointment_id, event, start, end, clinician_id, reason)
        audit.record(db, clinician_id, "appointment_changed", "appointment", appointment_id, row["patient_id"])
        return db.execute(query, (appointment_id, clinician_id)).fetchone()


def listing(clinician_id: int, start: float, end: float, patient_id: int | None, limit: int):
    with connect() as db:
        return db.execute(
            SELECT + "WHERE appointments.clinician_id = ? AND latest.starts_at >= ? "
            "AND latest.starts_at < ? AND (? IS NULL OR appointments.patient_id = ?) "
            "ORDER BY latest.starts_at, appointments.id LIMIT ?",
            (clinician_id, start, end, patient_id, patient_id, limit),
        ).fetchall()


def history(clinician_id: int, appointment_id: int) -> list[sqlite3.Row] | None:
    with connect() as db:
        if not db.execute(
            "SELECT 1 FROM appointments WHERE id = ? AND clinician_id = ?", (appointment_id, clinician_id)
        ).fetchone():
            return None
        return db.execute(
            "SELECT event, starts_at, ends_at, reason, actor_id, created_at FROM appointment_events "
            "WHERE appointment_id = ? ORDER BY id",
            (appointment_id,),
        ).fetchall()
