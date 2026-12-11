"""The question ledger: open questions for a patient, kept across sessions.

A question comes from the psychologist's bank and is raised when its trigger applies. Everything
that happens to it afterwards is a new row in `question_events`; nothing is edited or deleted.
Its state is its latest event. A session passing without a question being asked changes nothing:
it stays open and its age is shown.

States: raised, asked, parked, resumed are open. answered, not_relevant, dropped are final.
Safety questions cannot be parked or dropped, and never self-close.
"""

import sqlite3
from datetime import date, datetime, timedelta, timezone

from app import audit
from app.auth.store import connect, now
from app.clinical import findings as findings_store
from app.engine import checklists, questions as bank
from app.engine.evaluator import evaluate

NAIROBI = timezone(timedelta(hours=3))
OPEN = ("raised", "asked", "parked", "resumed")
MOVES = {
    "raised": {"asked", "answered", "parked", "not_relevant", "dropped"},
    "resumed": {"asked", "answered", "parked", "not_relevant", "dropped"},
    "asked": {"answered", "parked", "not_relevant", "dropped"},
    "parked": {"resumed", "asked", "answered", "not_relevant", "dropped"},
}
NEEDS_REASON = {"not_relevant", "dropped"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    bank_id TEXT NOT NULL,
    bank_sha TEXT NOT NULL,
    approved_by TEXT,
    placeholder INTEGER NOT NULL CHECK (placeholder IN (0, 1)),
    text TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('safety', 'diagnostic', 'reflection')),
    trigger_kind TEXT NOT NULL,
    checklist_id TEXT,
    criterion_id TEXT,
    source TEXT NOT NULL CHECK (source IN ('system', 'clinician', 'ai')),
    created_by INTEGER REFERENCES users(id),
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS questions_patient ON questions (patient_id);
CREATE TABLE IF NOT EXISTS question_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    event TEXT NOT NULL CHECK (event IN ('raised', 'asked', 'answered', 'parked', 'resumed', 'not_relevant', 'dropped')),
    reason TEXT,
    revisit_on TEXT,
    note_id INTEGER REFERENCES notes(id),
    actor_id INTEGER REFERENCES users(id),
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS question_events_question ON question_events (question_id);
CREATE TRIGGER IF NOT EXISTS questions_no_update BEFORE UPDATE ON questions
BEGIN SELECT RAISE(ABORT, 'questions cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS questions_no_delete BEFORE DELETE ON questions
BEGIN SELECT RAISE(ABORT, 'questions cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS questions_no_replace BEFORE INSERT ON questions
WHEN EXISTS (SELECT 1 FROM questions WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'questions cannot be replaced'); END;
CREATE TRIGGER IF NOT EXISTS question_events_no_update BEFORE UPDATE ON question_events
BEGIN SELECT RAISE(ABORT, 'question events cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS question_events_no_delete BEFORE DELETE ON question_events
BEGIN SELECT RAISE(ABORT, 'question events cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS question_events_no_replace BEFORE INSERT ON question_events
WHEN EXISTS (SELECT 1 FROM question_events WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'question events cannot be replaced'); END;
"""

# A question with its current state (its latest event).
SELECT = """
SELECT questions.*, latest.event AS state, latest.reason AS reason, latest.revisit_on AS revisit_on,
    latest.created_at AS changed_at
FROM questions
JOIN question_events AS latest ON latest.id = (
    SELECT MAX(id) FROM question_events WHERE question_id = questions.id)
JOIN patients ON patients.id = questions.patient_id
"""
OWNED = "WHERE patients.id = ? AND patients.clinician_id = ? "


class BadMove(Exception):
    pass


class ReasonNeeded(Exception):
    pass


class BadNote(Exception):
    pass


class UnknownQuestion(Exception):
    pass


def today() -> date:
    return datetime.fromtimestamp(now(), NAIROBI).date()


def _event(db, question_id, event, actor_id, reason=None, revisit_on=None, note_id=None):
    db.execute(
        "INSERT INTO question_events (question_id, event, reason, revisit_on, note_id, actor_id, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (question_id, event, reason, revisit_on, note_id, actor_id, now()),
    )


def _insert(db, patient_id, item, source, actor_id) -> int:
    trigger = item["trigger"]
    qid = db.execute(
        "INSERT INTO questions (patient_id, bank_id, bank_sha, approved_by, placeholder, text, category, "
        "trigger_kind, checklist_id, criterion_id, source, created_by, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
        (patient_id, item["id"], item["sha256"], item["approved_by"], int(item["placeholder"]), item["text"],
         item["category"], trigger["kind"], trigger.get("checklist"), trigger.get("criterion"), source,
         actor_id, now()),
    ).fetchall()[0]["id"]
    _event(db, qid, "raised", actor_id if source != "system" else None)
    audit.record(db, actor_id, "question_raised", "question", qid, patient_id)
    return qid


def _holds(trigger: dict, results: dict) -> bool:
    kind = trigger["kind"]
    if kind == "always":
        return True
    result = results.get(trigger["checklist"])
    if not result:
        return False
    if kind == "duration_unknown":
        return result["duration"]["status"] == "unknown"
    status = next((c["status"] for c in result["criteria"] if c["id"] == trigger["criterion"]), None)
    return status == ("unknown" if kind == "criterion_unknown" else "conflicting")


def _still_needed(row, results: dict) -> bool:
    """False once later findings have settled what the question was about."""
    return _holds({"kind": row["trigger_kind"], "checklist": row["checklist_id"], "criterion": row["criterion_id"]}, results)


def sync(clinician_id: int, patient_id: int) -> dict:
    """Raise questions whose trigger applies; close ones that later findings have settled.

    Safe to run again at any time. A question the clinician marked not relevant or dropped is not
    raised again. Returns how many were raised and closed.
    """
    lists = checklists.load_all()
    items = bank.load_all(lists)
    found, _ = findings_store.for_evaluation(clinician_id, patient_id)
    results = {c["id"]: evaluate(c, found) for c in lists}
    raised = closed = 0
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        owner = db.execute("SELECT 1 FROM patients WHERE id = ? AND clinician_id = ?", (patient_id, clinician_id)).fetchone()
        if not owner:
            return {"raised": 0, "closed": 0}
        rows = db.execute(SELECT + OWNED, (patient_id, clinician_id)).fetchall()
        for row in rows:
            if row["state"] in OPEN and row["category"] != "safety" and row["trigger_kind"] != "always" \
                    and not _still_needed(row, results):
                _event(db, row["id"], "answered", None, "Settled by later findings.")
                audit.record(db, clinician_id, "question_changed", "question", row["id"], patient_id)
                closed += 1
        for item in items:
            same = [r for r in rows if r["bank_id"] == item["id"]]
            blocked = any(r["state"] in OPEN or r["state"] in ("not_relevant", "dropped") for r in same)
            if item["trigger"]["kind"] == "always":
                blocked = bool(same)
            if not blocked and _holds(item["trigger"], results):
                _insert(db, patient_id, item, "system", clinician_id)
                raised += 1
    return {"raised": raised, "closed": closed}


def raise_from_bank(clinician_id: int, patient_id: int, bank_id: str) -> sqlite3.Row | None:
    """The clinician asks for one bank question by hand. None if the patient is not theirs."""
    item = next((i for i in bank.load_all(checklists.load_all()) if i["id"] == bank_id), None)
    if not item:
        raise UnknownQuestion
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM patients WHERE id = ? AND clinician_id = ?", (patient_id, clinician_id)).fetchone():
            return None
        qid = _insert(db, patient_id, item, "clinician", clinician_id)
        return db.execute(SELECT + "WHERE questions.id = ?", (qid,)).fetchone()


def change(clinician_id: int, patient_id: int, question_id: int, event: str, reason: str | None,
           revisit_on: str | None, note_id: int | None) -> sqlite3.Row | None:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(SELECT + OWNED + "AND questions.id = ?", (patient_id, clinician_id, question_id)).fetchone()
        if not row:
            return None
        if event not in MOVES.get(row["state"], ()):
            raise BadMove(f"A question that is '{row['state']}' cannot become '{event}'.")
        if row["category"] == "safety" and event in ("parked", "dropped"):
            raise BadMove("A safety question cannot be parked or dropped. Mark it answered, or not relevant with a reason.")
        if event in NEEDS_REASON and not (reason and len(reason.strip()) >= 3):
            raise ReasonNeeded
        if note_id is not None:
            ok = db.execute(
                "SELECT 1 FROM notes LEFT JOIN note_marks ON note_marks.note_id = notes.id "
                "WHERE notes.id = ? AND notes.patient_id = ? AND note_marks.note_id IS NULL", (note_id, patient_id)).fetchone()
            if not ok:
                raise BadNote
        _event(db, question_id, event, clinician_id, reason, revisit_on if event == "parked" else None,
               note_id if event == "answered" else None)
        audit.record(db, clinician_id, "question_changed", "question", question_id, patient_id)
        return db.execute(SELECT + "WHERE questions.id = ?", (question_id,)).fetchone()


def listing(clinician_id: int, patient_id: int, open_only: bool, limit: int, offset: int) -> list[sqlite3.Row]:
    with connect() as db:
        rows = db.execute(SELECT + OWNED + "ORDER BY questions.created_at, questions.id LIMIT 2000",
                          (patient_id, clinician_id)).fetchall()
    rows = [r for r in rows if not open_only or r["state"] in OPEN]
    return rows[offset: offset + limit]


def history(clinician_id: int, patient_id: int, question_id: int) -> list[sqlite3.Row] | None:
    with connect() as db:
        if not db.execute(SELECT + OWNED + "AND questions.id = ?", (patient_id, clinician_id, question_id)).fetchone():
            return None
        return db.execute(
            "SELECT * FROM question_events WHERE question_id = ? ORDER BY id", (question_id,)).fetchall()
