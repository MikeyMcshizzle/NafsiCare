"""Risk flags, the responses to them, and their log.

A flag is raised when a term matched, and also when the screen failed: an unchecked note
needs the same response.

A flag's status comes from its latest log entry. Nothing here can be updated or deleted.
An ignored flag goes to the clinician's current supervisor. With no usable supervisor it
stays unresolved as "escalation_failed" until one exists or the clinician acts.
"""

import sqlite3

from app import audit
from app.auth.store import connect, now

SCHEMA = """
BEGIN;
CREATE TABLE IF NOT EXISTS flags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    note_id INTEGER NOT NULL UNIQUE REFERENCES notes(id),
    clinician_id INTEGER NOT NULL REFERENCES users(id),
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS flag_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    flag_id INTEGER NOT NULL REFERENCES flags(id),
    actor_id INTEGER NOT NULL REFERENCES users(id),
    event TEXT NOT NULL CHECK (event IN ('raised', 'acknowledged', 'ignored', 'escalated',
        'escalation_failed', 'supervisor_closed', 'supervisor_reopened')),
    reason TEXT CHECK (reason IN ('false_match', 'historical_or_denied',
        'already_managed', 'other')),
    detail TEXT,
    supervisor_id INTEGER REFERENCES users(id),
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS flag_events_flag ON flag_events (flag_id);
CREATE TRIGGER IF NOT EXISTS flags_no_update BEFORE UPDATE ON flags
BEGIN SELECT RAISE(ABORT, 'flags cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS flags_no_delete BEFORE DELETE ON flags
BEGIN SELECT RAISE(ABORT, 'flags cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS flags_no_replace BEFORE INSERT ON flags
WHEN EXISTS (SELECT 1 FROM flags WHERE id = NEW.id OR note_id = NEW.note_id)
BEGIN SELECT RAISE(ABORT, 'flags cannot be replaced'); END;
CREATE TRIGGER IF NOT EXISTS flag_events_no_update BEFORE UPDATE ON flag_events
BEGIN SELECT RAISE(ABORT, 'the flag log cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS flag_events_no_delete BEFORE DELETE ON flag_events
BEGIN SELECT RAISE(ABORT, 'the flag log cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS flag_events_no_replace BEFORE INSERT ON flag_events
WHEN EXISTS (SELECT 1 FROM flag_events WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'the flag log cannot be replaced'); END;
-- What a clinician did after a flag had already escalated. It does not change the status.
CREATE TABLE IF NOT EXISTS flag_late_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    flag_id INTEGER NOT NULL REFERENCES flags(id),
    actor_id INTEGER NOT NULL REFERENCES users(id),
    detail TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TRIGGER IF NOT EXISTS flag_late_actions_no_update BEFORE UPDATE ON flag_late_actions
BEGIN SELECT RAISE(ABORT, 'the flag log cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS flag_late_actions_no_delete BEFORE DELETE ON flag_late_actions
BEGIN SELECT RAISE(ABORT, 'the flag log cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS flag_late_actions_no_replace BEFORE INSERT ON flag_late_actions
WHEN EXISTS (SELECT 1 FROM flag_late_actions WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'the flag log cannot be replaced'); END;
-- Earlier matched or failed screenings without a flag get one now.
INSERT INTO flags (note_id, clinician_id, created_at)
    SELECT notes.id, patients.clinician_id, note_screenings.created_at
    FROM note_screenings
    JOIN notes ON notes.id = note_screenings.note_id
    JOIN patients ON patients.id = notes.patient_id
    WHERE note_screenings.status IN ('matched', 'failed')
    AND notes.id NOT IN (SELECT note_id FROM flags);
INSERT INTO flag_events (flag_id, actor_id, event, created_at)
    SELECT id, clinician_id, 'raised', created_at FROM flags
    WHERE id NOT IN (SELECT flag_id FROM flag_events);
COMMIT;
"""

# "boss" is the clinician's supervisor, only if that account can act right now.
FLAG_SELECT = """
SELECT * FROM (
    SELECT flags.id, flags.note_id, flags.clinician_id, flags.created_at,
        owner.full_name AS clinician_name, notes.patient_id, notes.title, notes.content,
        note_screenings.matches, note_screenings.list_approved,
        note_screenings.status AS cause,
        note_marks.reason AS mark_reason, boss.id AS boss_id, last.created_at AS last_at,
        CASE
            WHEN last.event IN ('acknowledged', 'supervisor_closed') THEN 'closed'
            WHEN last.event IN ('raised', 'supervisor_reopened') THEN 'open'
            WHEN boss.id IS NULL THEN 'escalation_failed'
            ELSE 'escalated'
        END AS status
    FROM flags
    JOIN notes ON notes.id = flags.note_id
    JOIN note_screenings ON note_screenings.note_id = notes.id
    LEFT JOIN note_marks ON note_marks.note_id = notes.id
    JOIN users AS owner ON owner.id = flags.clinician_id
    LEFT JOIN users AS boss ON boss.id = owner.supervisor_id AND boss.id != owner.id
        AND boss.is_active = 1 AND boss.role = 'supervisor'
    JOIN flag_events AS last ON last.id =
        (SELECT MAX(id) FROM flag_events WHERE flag_id = flags.id)
)
"""
UNRESOLVED_FIRST = " ORDER BY status = 'closed', id DESC LIMIT ? OFFSET ?"


class WrongState(Exception):
    pass


class WrongReason(Exception):
    pass


class Reopened(Exception):
    """A supervisor reopened this flag; the clinician must act on it, not ignore it."""


def add_event(db, flag_id, actor_id, event, reason=None, detail=None, supervisor_id=None):
    db.execute(
        "INSERT INTO flag_events "
        "(flag_id, actor_id, event, reason, detail, supervisor_id, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (flag_id, actor_id, event, reason, detail, supervisor_id, now()),
    )


def raise_flag(db: sqlite3.Connection, note_id: int, clinician_id: int) -> None:
    """Called inside the transaction that saves the note."""
    flag_id = db.execute(
        "INSERT INTO flags (note_id, clinician_id, created_at) VALUES (?, ?, ?) RETURNING id",
        (note_id, clinician_id, now()),
    ).fetchall()[0]["id"]
    add_event(db, flag_id, clinician_id, "raised")


def _scope(supervising: bool) -> str:
    # A supervisor sees only flags that are waiting for their decision.
    return "boss_id = ? AND status = 'escalated'" if supervising else "clinician_id = ?"


def _with_log(db, flag) -> dict:
    events = db.execute(
        "SELECT flag_events.*, users.full_name AS actor_name FROM flag_events "
        "JOIN users ON users.id = flag_events.actor_id WHERE flag_id = ? "
        "ORDER BY flag_events.id",
        (flag["id"],),
    ).fetchall()
    late = db.execute(
        "SELECT 'late_action' AS event, users.full_name AS actor_name, NULL AS reason, "
        "detail, flag_late_actions.created_at FROM flag_late_actions "
        "JOIN users ON users.id = flag_late_actions.actor_id WHERE flag_id = ? "
        "ORDER BY flag_late_actions.id",
        (flag["id"],),
    ).fetchall()
    entries = sorted((dict(e) for e in [*events, *late]), key=lambda e: e["created_at"])
    return {**dict(flag), "events": entries}


def list_flags(user_id: int, supervising: bool, limit: int, offset: int) -> list[dict]:
    query = FLAG_SELECT + "WHERE " + _scope(supervising) + UNRESOLVED_FIRST
    with connect() as db:
        rows = db.execute(query, (user_id, limit, offset)).fetchall()
        return [_with_log(db, row) for row in rows]


def _find(db, user_id: int, flag_id: int, supervising: bool):
    query = FLAG_SELECT + "WHERE id = ? AND " + _scope(supervising)
    return db.execute(query, (flag_id, user_id)).fetchone()


def get_flag(user_id: int, flag_id: int, supervising: bool) -> dict | None:
    with connect() as db:
        row = _find(db, user_id, flag_id, supervising)
        return _with_log(db, row) if row else None


def acknowledge(clinician_id: int, flag_id: int, action: str) -> dict | None:
    """Close the flag, or, once it has escalated, only add the action to the log."""
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        flag = _find(db, clinician_id, flag_id, False)
        if not flag:
            return None
        if flag["status"] == "closed":
            raise WrongState
        if flag["status"] == "escalated":
            db.execute(
                "INSERT INTO flag_late_actions (flag_id, actor_id, detail, created_at) "
                "VALUES (?, ?, ?, ?)",
                (flag_id, clinician_id, action, now()),
            )
        else:
            add_event(db, flag_id, clinician_id, "acknowledged", detail=action)
        audit.record(
            db,
            clinician_id,
            "flag_late_action" if flag["status"] == "escalated" else "flag_acknowledged",
            "flag",
            flag_id,
            flag["patient_id"],
        )
        return _with_log(db, _find(db, clinician_id, flag_id, False))


def ignore(clinician_id: int, flag_id: int, reason: str, detail: str) -> dict | None:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        flag = _find(db, clinician_id, flag_id, False)
        if not flag:
            return None
        if flag["status"] not in ("open", "escalation_failed"):
            raise WrongState
        if flag["cause"] == "failed" and reason == "false_match":
            raise WrongReason
        if db.execute(
            "SELECT 1 FROM flag_events WHERE flag_id = ? AND event = 'supervisor_reopened'",
            (flag_id,),
        ).fetchone():
            raise Reopened
        add_event(db, flag_id, clinician_id, "ignored", reason=reason, detail=detail)
        outcome = "escalated" if flag["boss_id"] else "escalation_failed"
        add_event(db, flag_id, clinician_id, outcome, supervisor_id=flag["boss_id"])
        audit.record(db, clinician_id, "flag_ignored", "flag", flag_id, flag["patient_id"])
        return _with_log(db, _find(db, clinician_id, flag_id, False))


def decide(supervisor_id: int, flag_id: int, close: bool, detail: str) -> dict | None:
    """None unless the flag is waiting for this supervisor."""
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        flag = _find(db, supervisor_id, flag_id, True)
        if not flag:
            return None
        event = "supervisor_closed" if close else "supervisor_reopened"
        add_event(db, flag_id, supervisor_id, event, detail=detail, supervisor_id=supervisor_id)
        audit.record(
            db,
            supervisor_id,
            "flag_decision_close" if close else "flag_decision_reopen",
            "flag",
            flag_id,
            flag["patient_id"],
        )
        row = db.execute(FLAG_SELECT + "WHERE id = ?", (flag_id,)).fetchone()
        return _with_log(db, row)
