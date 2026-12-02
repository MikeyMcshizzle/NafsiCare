"""Patients and session notes, readable only by the clinician who owns the patient.

Every query takes the signed-in clinician's id, so ownership is checked in the database
query itself. Notes and the marks on them cannot be changed, replaced or deleted; the
database enforces that. A wrong note is marked by its author and stays on the record.
"""

import json
import sqlite3

from app import audit
from app.auth.store import connect, now
from app.clinical.flags import raise_flag

SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinician_id INTEGER NOT NULL REFERENCES users(id),
    full_name TEXT NOT NULL,
    date_of_birth TEXT,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS patients_owner ON patients (clinician_id);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    author_id INTEGER NOT NULL REFERENCES users(id),
    session_date TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS notes_patient ON notes (patient_id);
CREATE TRIGGER IF NOT EXISTS notes_no_update BEFORE UPDATE ON notes
BEGIN SELECT RAISE(ABORT, 'notes cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS notes_no_delete BEFORE DELETE ON notes
BEGIN SELECT RAISE(ABORT, 'notes cannot be deleted'); END;
-- INSERT OR REPLACE would otherwise overwrite a note without firing the delete trigger.
CREATE TRIGGER IF NOT EXISTS notes_no_replace BEFORE INSERT ON notes
WHEN EXISTS (SELECT 1 FROM notes WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'notes cannot be replaced'); END;
CREATE TABLE IF NOT EXISTS note_marks (
    note_id INTEGER PRIMARY KEY REFERENCES notes(id),
    author_id INTEGER NOT NULL REFERENCES users(id),
    reason TEXT NOT NULL CHECK (reason IN ('wrong_patient', 'wrong_content', 'duplicate')),
    explanation TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TRIGGER IF NOT EXISTS note_marks_no_update BEFORE UPDATE ON note_marks
BEGIN SELECT RAISE(ABORT, 'note marks cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS note_marks_no_delete BEFORE DELETE ON note_marks
BEGIN SELECT RAISE(ABORT, 'note marks cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS note_marks_no_replace BEFORE INSERT ON note_marks
WHEN EXISTS (SELECT 1 FROM note_marks WHERE note_id = NEW.note_id)
BEGIN SELECT RAISE(ABORT, 'note marks cannot be replaced'); END;
CREATE TABLE IF NOT EXISTS note_screenings (
    note_id INTEGER PRIMARY KEY REFERENCES notes(id),
    status TEXT NOT NULL CHECK (status IN ('matched', 'no_match', 'failed')),
    list_digest TEXT,
    list_approved INTEGER NOT NULL,
    matches TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TRIGGER IF NOT EXISTS note_screenings_no_update BEFORE UPDATE ON note_screenings
BEGIN SELECT RAISE(ABORT, 'screenings cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS note_screenings_no_delete BEFORE DELETE ON note_screenings
BEGIN SELECT RAISE(ABORT, 'screenings cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS note_screenings_no_replace BEFORE INSERT ON note_screenings
WHEN EXISTS (SELECT 1 FROM note_screenings WHERE note_id = NEW.note_id)
BEGIN SELECT RAISE(ABORT, 'screenings cannot be replaced'); END;
"""

# A note together with its mark and screening, if it has them.
NOTE_SELECT = """
SELECT notes.*, note_marks.reason AS mark_reason,
    note_marks.explanation AS mark_explanation, note_marks.author_id AS mark_author_id,
    note_marks.created_at AS mark_created_at,
    note_screenings.status AS screen_status,
    note_screenings.list_approved AS screen_list_approved,
    note_screenings.matches AS screen_matches,
    flags.id AS flag_id
FROM notes
JOIN patients ON patients.id = notes.patient_id
LEFT JOIN note_marks ON note_marks.note_id = notes.id
LEFT JOIN note_screenings ON note_screenings.note_id = notes.id
LEFT JOIN flags ON flags.note_id = notes.id
"""


def create_patient(clinician_id: int, full_name: str, date_of_birth: str | None) -> sqlite3.Row:
    with connect() as db:
        patient = db.execute(
            "INSERT INTO patients (clinician_id, full_name, date_of_birth, created_at) "
            "VALUES (?, ?, ?, ?) RETURNING *",
            (clinician_id, full_name, date_of_birth, now()),
        ).fetchall()[0]
        audit.record(db, clinician_id, "patient_created", "patient", patient["id"], patient["id"])
        return patient


def list_patients(clinician_id: int, limit: int, offset: int) -> list[sqlite3.Row]:
    with connect() as db:
        return db.execute(
            "SELECT * FROM patients WHERE clinician_id = ? ORDER BY id DESC LIMIT ? OFFSET ?",
            (clinician_id, limit, offset),
        ).fetchall()


def get_patient(clinician_id: int, patient_id: int) -> sqlite3.Row | None:
    with connect() as db:
        return db.execute(
            "SELECT * FROM patients WHERE id = ? AND clinician_id = ?",
            (patient_id, clinician_id),
        ).fetchone()


def create_note(
    clinician_id: int,
    patient_id: int,
    session_date: str,
    title: str,
    content: str,
    screening: dict,
) -> sqlite3.Row | None:
    """Return None, saving nothing, unless this clinician owns the patient."""
    with connect() as db:
        rows = db.execute(
            "INSERT INTO notes (patient_id, author_id, session_date, title, content, created_at) "
            "SELECT id, ?, ?, ?, ?, ? FROM patients WHERE id = ? AND clinician_id = ? "
            "RETURNING *",
            (clinician_id, session_date, title, content, now(), patient_id, clinician_id),
        ).fetchall()
        if not rows:
            return None
        # Same transaction: a note is never saved without its screening result.
        db.execute(
            "INSERT INTO note_screenings "
            "(note_id, status, list_digest, list_approved, matches, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                rows[0]["id"],
                screening["status"],
                screening["list_digest"],
                screening["list_approved"],
                json.dumps(screening["matches"]),
                now(),
            ),
        )
        audit.record(db, clinician_id, "note_created", "note", rows[0]["id"], patient_id)
        if screening["status"] in ("matched", "failed"):
            raise_flag(db, rows[0]["id"], clinician_id)
        return db.execute(NOTE_SELECT + "WHERE notes.id = ?", (rows[0]["id"],)).fetchone()


def list_notes(clinician_id: int, patient_id: int, limit: int, offset: int) -> list[sqlite3.Row]:
    with connect() as db:
        return db.execute(
            NOTE_SELECT + "WHERE patients.id = ? AND patients.clinician_id = ? "
            "ORDER BY notes.session_date DESC, notes.id DESC LIMIT ? OFFSET ?",
            (patient_id, clinician_id, limit, offset),
        ).fetchall()


class NotAuthor(Exception):
    pass


class AlreadyMarked(Exception):
    pass


def mark_note(
    clinician_id: int, patient_id: int, note_id: int, reason: str, explanation: str
) -> sqlite3.Row | None:
    """Mark a note as wrong. None means this clinician has no such note."""
    query = NOTE_SELECT + "WHERE notes.id = ? AND patients.id = ? AND patients.clinician_id = ?"
    key = (note_id, patient_id, clinician_id)
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        note = db.execute(query, key).fetchone()
        if not note:
            return None
        if note["author_id"] != clinician_id:
            raise NotAuthor
        if note["mark_reason"]:
            raise AlreadyMarked
        db.execute(
            "INSERT INTO note_marks (note_id, author_id, reason, explanation, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (note_id, clinician_id, reason, explanation, now()),
        )
        audit.record(db, clinician_id, "note_marked", "note", note_id, patient_id)
        return db.execute(query, key).fetchone()
