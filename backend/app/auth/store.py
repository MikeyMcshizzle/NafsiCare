"""SQLite storage for accounts, sessions and failed sign-in attempts."""

import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager

from app import audit
from app.auth import security
from app.core.config import get_settings

MAX_ATTEMPTS = 5
LOCKOUT_SECONDS = 15 * 60

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    role TEXT NOT NULL DEFAULT 'clinician' CHECK (role IN ('clinician', 'supervisor')),
    supervisor_id INTEGER REFERENCES users(id),
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    last_seen REAL NOT NULL,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS login_attempts (
    email TEXT NOT NULL,
    address TEXT NOT NULL,
    attempted_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS login_attempts_key ON login_attempts (email, address);
"""


def now() -> float:
    return time.time()


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """One transaction per block: commit on success, roll back on error."""
    connection = sqlite3.connect(get_settings().database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db() -> None:
    with connect() as db:
        db.executescript(SCHEMA)
        db.executescript(audit.SCHEMA)
        # Databases created before roles existed gain the two new columns.
        columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
        if "role" not in columns:
            db.execute(
                "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'clinician' "
                "CHECK (role IN ('clinician', 'supervisor'))"
            )
        if "supervisor_id" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN supervisor_id INTEGER REFERENCES users(id)")


def normalise_email(email: str) -> str:
    return email.strip().lower()


def check_password_rules(password: str) -> None:
    if not security.MIN_PASSWORD_LENGTH <= len(password) <= security.MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be {security.MIN_PASSWORD_LENGTH} to "
            f"{security.MAX_PASSWORD_LENGTH} characters."
        )


def create_user(email: str, full_name: str, password: str) -> None:
    email, full_name = normalise_email(email), full_name.strip()
    if "@" not in email or not full_name:
        raise ValueError("A valid email and a full name are required.")
    check_password_rules(password)
    try:
        with connect() as db:
            new = db.execute(
                "INSERT INTO users (email, full_name, password_hash, created_at) "
                "VALUES (?, ?, ?, ?) RETURNING id",
                (email, full_name, security.hash_password(password), now()),
            ).fetchall()[0]
            audit.record(db, None, "account_created", "user", new["id"])
    except sqlite3.IntegrityError as error:
        raise ValueError("An account with that email already exists.") from error


def _require_change(changed: int) -> None:
    if not changed:
        raise ValueError("No account has that email.")


def reset_password(email: str, password: str) -> None:
    """Set a new password, end that user's sessions and clear any lockout."""
    email = normalise_email(email)
    check_password_rules(password)
    with connect() as db:
        _require_change(
            db.execute(
                "UPDATE users SET password_hash = ? WHERE email = ?",
                (security.hash_password(password), email),
            ).rowcount
        )
        db.execute(
            "DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = ?)",
            (email,),
        )
        db.execute("DELETE FROM login_attempts WHERE email = ?", (email,))
        who = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        audit.record(db, None, "password_reset", "user", who["id"])


def set_active(email: str, active: bool) -> None:
    email = normalise_email(email)
    with connect() as db:
        if not active:
            # Flags ignored by their clinicians would have nobody to go to.
            assigned = db.execute(
                "SELECT 1 FROM users AS clinician JOIN users AS boss ON boss.id = "
                "clinician.supervisor_id WHERE boss.email = ? AND clinician.is_active = 1",
                (email,),
            ).fetchone()
            if assigned:
                raise ValueError("Reassign this supervisor's clinicians before disabling them.")
        _require_change(
            db.execute(
                "UPDATE users SET is_active = ? WHERE email = ?", (int(active), email)
            ).rowcount
        )
        who = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        audit.record(db, None, "account_enabled" if active else "account_disabled", "user", who["id"])
        if not active:
            db.execute(
                "DELETE FROM sessions WHERE user_id = (SELECT id FROM users WHERE email = ?)",
                (email,),
            )


def _account(db: sqlite3.Connection, email: str) -> sqlite3.Row:
    user = db.execute(
        "SELECT * FROM users WHERE email = ?", (normalise_email(email),)
    ).fetchone()
    _require_change(1 if user else 0)
    return user


def set_role(email: str, role: str) -> None:
    if role not in ("clinician", "supervisor"):
        raise ValueError("Role must be clinician or supervisor.")
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        user = _account(db, email)
        supervises = db.execute(
            "SELECT 1 FROM users WHERE supervisor_id = ?", (user["id"],)
        ).fetchone()
        if role == "clinician" and supervises:
            raise ValueError("Reassign this supervisor's clinicians first.")
        db.execute("UPDATE users SET role = ? WHERE id = ?", (role, user["id"]))
        audit.record(db, None, "role_changed", "user", user["id"])


def assign_supervisor(clinician_email: str, supervisor_email: str) -> None:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        clinician = _account(db, clinician_email)
        supervisor = _account(db, supervisor_email)
        if clinician["id"] == supervisor["id"]:
            raise ValueError("Nobody can supervise themselves.")
        if supervisor["role"] != "supervisor" or not supervisor["is_active"]:
            raise ValueError("Choose an active account with the supervisor role.")
        db.execute(
            "UPDATE users SET supervisor_id = ? WHERE id = ?",
            (supervisor["id"], clinician["id"]),
        )
        audit.record(db, None, "supervisor_assigned", "user", clinician["id"])


def reserve_attempt(email: str, address: str) -> int:
    """Count this attempt before checking the password.

    Returns 0 if it may proceed, otherwise the seconds left to wait. Counting first,
    under a write lock, stops parallel requests from slipping past the limit.
    """
    current = now()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        # Forget a pair's attempts only after 15 quiet minutes, so a lockout lasts the full time.
        db.execute(
            "DELETE FROM login_attempts WHERE (email, address) IN ("
            "SELECT email, address FROM login_attempts GROUP BY email, address "
            "HAVING MAX(attempted_at) <= ?)",
            (current - LOCKOUT_SECONDS,),
        )
        row = db.execute(
            "SELECT COUNT(*) AS total, MAX(attempted_at) AS latest FROM login_attempts "
            "WHERE email = ? AND address = ?",
            (email, address),
        ).fetchone()
        if row["total"] >= MAX_ATTEMPTS:
            return max(1, int(row["latest"] + LOCKOUT_SECONDS - current))
        db.execute("INSERT INTO login_attempts VALUES (?, ?, ?)", (email, address, current))
    return 0


def sign_in(email: str, password: str, address: str) -> tuple[str, sqlite3.Row] | None:
    """Return a new session token and the user, or None for any wrong credential."""
    with connect() as db:
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    stored = user["password_hash"] if user else security.DUMMY_HASH
    matches = security.verify_password(password, stored)
    if not user or not matches or not user["is_active"]:
        if user:  # Unknown emails are not logged, so guessing cannot flood the log.
            with connect() as db:
                audit.record(db, user["id"], "sign_in_failed", "user", user["id"])
        return None

    token = security.new_session_token()
    current = now()
    with connect() as db:
        db.execute(
            "DELETE FROM login_attempts WHERE email = ? AND address = ?", (email, address)
        )
        db.execute("DELETE FROM sessions WHERE expires_at <= ?", (current,))
        # Insert only if the account and password are unchanged since the check above.
        inserted = db.execute(
            "INSERT INTO sessions (token_hash, user_id, last_seen, expires_at) "
            "SELECT ?, id, ?, ? FROM users "
            "WHERE id = ? AND is_active = 1 AND password_hash = ?",
            (
                security.hash_token(token),
                current,
                current + get_settings().session_max_hours * 3600,
                user["id"],
                stored,
            ),
        ).rowcount
        if inserted:
            audit.record(db, user["id"], "sign_in", "user", user["id"])
    return (token, user) if inserted else None


def session_user(token: str, *, touch: bool = False) -> sqlite3.Row | None:
    """Return the signed-in user. Only `touch=True` (real activity) delays idle expiry."""
    token_hash = security.hash_token(token)
    current = now()
    idle_cutoff = current - get_settings().session_idle_minutes * 60
    with connect() as db:
        user = db.execute(
            "SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id "
            "WHERE token_hash = ? AND expires_at > ? AND last_seen > ? AND is_active = 1",
            (token_hash, current, idle_cutoff),
        ).fetchone()
        if not user:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        elif touch:
            db.execute(
                "UPDATE sessions SET last_seen = ? WHERE token_hash = ?",
                (current, token_hash),
            )
    return user


def end_session(token: str) -> None:
    with connect() as db:
        owner = db.execute(
            "SELECT user_id FROM sessions WHERE token_hash = ?", (security.hash_token(token),)
        ).fetchone()
        if owner:
            audit.record(db, owner["user_id"], "sign_out", "user", owner["user_id"])
        db.execute(
            "DELETE FROM sessions WHERE token_hash = ?", (security.hash_token(token),)
        )
