"""Findings: small dated facts about a patient, each tied to a saved note and backed by a quote.

A finding cannot be changed or deleted. A clinician may reject one with a reason; the rejection
is a separate row and the finding stays on record. Every quote must appear word for word in the
note it came from, so nothing can be recorded that the note does not say.
"""

import sqlite3
import unicodedata

from app import audit
from app.auth.store import connect, now

SCHEMA = """
CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    note_id INTEGER NOT NULL REFERENCES notes(id),
    label TEXT NOT NULL,
    presence TEXT NOT NULL CHECK (presence IN ('present', 'absent', 'uncertain')),
    subject TEXT NOT NULL CHECK (subject IN ('client', 'other')),
    timing TEXT NOT NULL CHECK (timing IN ('current', 'past', 'hypothetical')),
    period_start TEXT,
    period_end TEXT,
    quote TEXT NOT NULL CHECK (length(quote) BETWEEN 1 AND 500),
    source TEXT NOT NULL CHECK (source IN ('clinician', 'ai')),
    extractor_version TEXT,
    created_by INTEGER NOT NULL REFERENCES users(id),
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS findings_patient ON findings (patient_id);
CREATE INDEX IF NOT EXISTS findings_note ON findings (note_id);
CREATE TABLE IF NOT EXISTS finding_rejections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finding_id INTEGER NOT NULL UNIQUE REFERENCES findings(id),
    reason TEXT NOT NULL CHECK (length(trim(reason)) >= 3),
    rejected_by INTEGER NOT NULL REFERENCES users(id),
    created_at REAL NOT NULL
);
CREATE TRIGGER IF NOT EXISTS findings_no_update BEFORE UPDATE ON findings
BEGIN SELECT RAISE(ABORT, 'findings cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS findings_no_delete BEFORE DELETE ON findings
BEGIN SELECT RAISE(ABORT, 'findings cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS findings_no_replace BEFORE INSERT ON findings
WHEN EXISTS (SELECT 1 FROM findings WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'findings cannot be replaced'); END;
CREATE TRIGGER IF NOT EXISTS finding_rejections_no_update BEFORE UPDATE ON finding_rejections
BEGIN SELECT RAISE(ABORT, 'rejections cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS finding_rejections_no_delete BEFORE DELETE ON finding_rejections
BEGIN SELECT RAISE(ABORT, 'rejections cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS finding_rejections_no_replace BEFORE INSERT ON finding_rejections
WHEN EXISTS (SELECT 1 FROM finding_rejections WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'rejections cannot be replaced'); END;
"""

# A finding with its session date, its rejection if any, and whether its note was marked wrong.
SELECT = """
SELECT findings.*, notes.session_date AS session_date,
    finding_rejections.reason AS reject_reason, finding_rejections.created_at AS rejected_at,
    (note_marks.note_id IS NOT NULL) AS note_marked
FROM findings
JOIN notes ON notes.id = findings.note_id
JOIN patients ON patients.id = findings.patient_id
LEFT JOIN finding_rejections ON finding_rejections.finding_id = findings.id
LEFT JOIN note_marks ON note_marks.note_id = notes.id
"""


class NoteMarked(Exception):
    pass


class QuoteNotInNote(Exception):
    pass


class AlreadyRejected(Exception):
    pass


def _same(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def create(
    clinician_id: int, patient_id: int, note_id: int, label: str, presence: str, subject: str,
    timing: str, period_start: str | None, period_end: str | None, quote: str,
) -> sqlite3.Row | None:
    """None means this clinician has no such note for this patient."""
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        note = db.execute(
            "SELECT notes.content, note_marks.note_id AS marked FROM notes "
            "JOIN patients ON patients.id = notes.patient_id "
            "LEFT JOIN note_marks ON note_marks.note_id = notes.id "
            "WHERE notes.id = ? AND patients.id = ? AND patients.clinician_id = ?",
            (note_id, patient_id, clinician_id),
        ).fetchone()
        if not note:
            return None
        if note["marked"]:
            raise NoteMarked
        if _same(quote) not in _same(note["content"]):
            raise QuoteNotInNote
        created = db.execute(
            "INSERT INTO findings (patient_id, note_id, label, presence, subject, timing, period_start, "
            "period_end, quote, source, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'clinician', ?, ?) RETURNING id",
            (patient_id, note_id, label, presence, subject, timing, period_start, period_end, quote,
             clinician_id, now()),
        ).fetchall()[0]["id"]
        audit.record(db, clinician_id, "finding_created", "finding", created, patient_id)
        return db.execute(SELECT + "WHERE findings.id = ?", (created,)).fetchone()


def reject(clinician_id: int, patient_id: int, finding_id: int, reason: str) -> sqlite3.Row | None:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        found = db.execute(
            SELECT + "WHERE findings.id = ? AND patients.id = ? AND patients.clinician_id = ?",
            (finding_id, patient_id, clinician_id),
        ).fetchone()
        if not found:
            return None
        if found["reject_reason"]:
            raise AlreadyRejected
        db.execute(
            "INSERT INTO finding_rejections (finding_id, reason, rejected_by, created_at) VALUES (?, ?, ?, ?)",
            (finding_id, reason, clinician_id, now()),
        )
        audit.record(db, clinician_id, "finding_rejected", "finding", finding_id, patient_id)
        return db.execute(SELECT + "WHERE findings.id = ?", (finding_id,)).fetchone()


def listing(clinician_id: int, patient_id: int, limit: int, offset: int) -> list[sqlite3.Row]:
    with connect() as db:
        return db.execute(
            SELECT + "WHERE patients.id = ? AND patients.clinician_id = ? "
            "ORDER BY notes.session_date, findings.id LIMIT ? OFFSET ?",
            (patient_id, clinician_id, limit, offset),
        ).fetchall()


def for_evaluation(clinician_id: int, patient_id: int) -> tuple[list[dict], dict]:
    """Every finding as the evaluator wants it, plus which notes the answer rests on."""
    with connect() as db:
        rows = db.execute(
            SELECT + "WHERE patients.id = ? AND patients.clinician_id = ? ORDER BY findings.id LIMIT 5000",
            (patient_id, clinician_id),
        ).fetchall()
        notes = db.execute(
            "SELECT COUNT(*) AS total, SUM(note_marks.note_id IS NOT NULL) AS marked, "
            "SUM(note_marks.note_id IS NULL AND EXISTS (SELECT 1 FROM findings WHERE findings.note_id = notes.id)) "
            "AS with_findings FROM notes JOIN patients ON patients.id = notes.patient_id "
            "LEFT JOIN note_marks ON note_marks.note_id = notes.id "
            "WHERE patients.id = ? AND patients.clinician_id = ?",
            (patient_id, clinician_id),
        ).fetchone()
    findings = [
        {
            "id": r["id"], "label": r["label"], "presence": r["presence"], "subject": r["subject"],
            "timing": r["timing"], "period_start": r["period_start"], "period_end": r["period_end"],
            "when": r["session_date"], "rejected": bool(r["reject_reason"]) or bool(r["note_marked"]),
        }
        for r in rows
    ]
    basis = {
        "notes": notes["total"] or 0,
        "notes_marked_wrong": notes["marked"] or 0,
        "notes_with_findings": notes["with_findings"] or 0,
        "findings": len(findings),
    }
    return findings, basis
