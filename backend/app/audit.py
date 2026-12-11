"""Append-only audit log of who did what to which record.

Rows hold ids and action names only, never note text, names or free text. Each row carries a
hash chained to the one before it, so an edited or removed row shows up in `verify`. Someone
who can write to the database file could rebuild the whole chain, so copy `head()` somewhere
outside the server now and then.

A record that cannot be written raises AuditError, and the action is refused.
"""

import hashlib
import sqlite3

GENESIS = "0" * 64

ACTIONS = frozenset(
    {
        "sign_in",
        "sign_out",
        "sign_in_failed",
        "patients_listed",
        "patient_created",
        "patient_opened",
        "notes_read",
        "note_created",
        "note_marked",
        "question_raised",
        "question_changed",
        "questions_read",
        "appointment_created",
        "appointment_changed",
        "diary_viewed",
        "finding_created",
        "finding_rejected",
        "findings_read",
        "differential_viewed",
        "flag_acknowledged",
        "flag_late_action",
        "flag_ignored",
        "flag_decision_close",
        "flag_decision_reopen",
        "flag_seen_by_supervisor",
        "access_denied",
        "account_created",
        "account_enabled",
        "account_disabled",
        "password_reset",
        "role_changed",
        "supervisor_assigned",
    }
)

# No CHECK on the action name: SQLite cannot change one later without rebuilding the table.
SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL NOT NULL,
    actor_id INTEGER REFERENCES users(id),
    actor_role TEXT NOT NULL,
    action TEXT NOT NULL,
    target_type TEXT,
    target_id INTEGER,
    patient_id INTEGER,
    once_key TEXT UNIQUE,
    prev_hash TEXT NOT NULL,
    hash TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_patient ON audit_log (patient_id);
CREATE INDEX IF NOT EXISTS audit_actor ON audit_log (actor_id);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'the audit log cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'the audit log cannot be deleted'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_replace BEFORE INSERT ON audit_log
WHEN EXISTS (SELECT 1 FROM audit_log WHERE id = NEW.id)
BEGIN SELECT RAISE(ABORT, 'the audit log cannot be replaced'); END;
"""


class AuditError(Exception):
    """The action could not be recorded, so it must not go ahead."""


def _digest(prev, at, actor_id, role, action, target_type, target_id, patient_id, once_key):
    fields = (prev, repr(at), actor_id, role, action, target_type, target_id, patient_id, once_key)
    return hashlib.sha256("|".join(str(field) for field in fields).encode("utf-8")).hexdigest()


def record(
    db: sqlite3.Connection,
    actor_id: int | None,
    action: str,
    target_type: str | None = None,
    target_id: int | None = None,
    patient_id: int | None = None,
    once_key: str | None = None,
) -> bool:
    """Add one row, inside the caller's transaction. False means `once_key` was already used.

    actor_id None means the admin command line.
    """
    if action not in ACTIONS:
        raise ValueError(f"Unknown audit action: {action}")
    from app.auth import store  # Imported here: store imports this module.

    try:
        if once_key and db.execute(
            "SELECT 1 FROM audit_log WHERE once_key = ?", (once_key,)
        ).fetchone():
            return False
        if not db.in_transaction:
            db.execute("BEGIN IMMEDIATE")  # One writer at a time keeps the chain in order.
            if once_key and db.execute(
                "SELECT 1 FROM audit_log WHERE once_key = ?", (once_key,)
            ).fetchone():
                return False
        if actor_id is None:
            role = "admin"
        else:
            user = db.execute("SELECT role FROM users WHERE id = ?", (actor_id,)).fetchone()
            if not user:
                raise AuditError("Unknown actor.")
            role = user["role"]
        last = db.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
        prev = last["hash"] if last else GENESIS
        at = store.now()
        fields = (at, actor_id, role, action, target_type, target_id, patient_id, once_key)
        db.execute(
            "INSERT INTO audit_log (at, actor_id, actor_role, action, target_type, target_id, "
            "patient_id, once_key, prev_hash, hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*fields, prev, _digest(prev, *fields)),
        )
        return True
    except sqlite3.Error as error:
        raise AuditError("The audit log could not be written.") from error


def log(actor_id: int | None, action: str, **target) -> bool:
    """Record one access on its own, for reads that have no other transaction."""
    from app.auth import store

    with store.connect() as db:
        return record(db, actor_id, action, **target)


def verify(db: sqlite3.Connection) -> tuple[int, int | None]:
    """Return (rows checked, id of the first row that does not fit the chain, or None)."""
    prev, count = GENESIS, 0
    rows = db.execute(
        "SELECT id, at, actor_id, actor_role, action, target_type, target_id, patient_id, "
        "once_key, prev_hash, hash FROM audit_log ORDER BY id"
    )
    for row in rows:
        count += 1
        expected = _digest(prev, *tuple(row)[1:9])
        if row["prev_hash"] != prev or row["hash"] != expected:
            return count, row["id"]
        prev = row["hash"]
    return count, None


def head(db: sqlite3.Connection) -> tuple[int, str]:
    """The number of rows and the latest hash. Keep a copy outside the server."""
    last = db.execute("SELECT id, hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
    count = db.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    return count, last["hash"] if last else GENESIS
