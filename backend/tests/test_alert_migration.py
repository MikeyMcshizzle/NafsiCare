import sqlite3

from fastapi.testclient import TestClient
from test_patients import database  # noqa: F401

from app.auth import store
from app.clinical import alerts
from app.main import app

OLD_ALERTS = """
CREATE TABLE alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient_id INTEGER NOT NULL REFERENCES users(id),
    kind TEXT NOT NULL CHECK (kind IN ('needs_response', 'reminder', 'escalated',
        'escalation_failed', 'daily_summary')),
    flag_ids TEXT NOT NULL,
    once_key TEXT NOT NULL UNIQUE,
    created_at REAL NOT NULL
)
"""


def test_an_older_alerts_table_is_rebuilt_without_losing_rows_or_links():
    with TestClient(app):  # The fixture started the app; this restarts it harmlessly.
        pass
    with store.connect() as db:
        # Put the database back as the previous release left it, with data in every table.
        db.execute("DROP TABLE summary_items")
        db.execute("DROP TABLE alerts")
        db.execute(OLD_ALERTS)
        db.execute("INSERT INTO alerts VALUES (7, 1, 'reminder', '[1]', 'old-key', 5.0)")
        db.execute(
            "CREATE TABLE summary_items (event_id INTEGER PRIMARY KEY, "
            "alert_id INTEGER NOT NULL REFERENCES alerts(id))"
        )
        db.execute("INSERT INTO summary_items VALUES (3, 7)")
    for _ in range(2):  # The second run must change nothing.
        alerts.migrate()
    with store.connect() as db:
        assert "supervisor_overdue" in db.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'alerts'"
        ).fetchone()["sql"]
        assert [tuple(r) for r in db.execute("SELECT id, kind, once_key FROM alerts")] == [
            (7, "reminder", "old-key")
        ]
        assert db.execute("SELECT alert_id FROM summary_items").fetchone()[0] == 7
        assert [r for r in db.execute("PRAGMA foreign_key_check") if r[2] == "alerts"] == []
        assert db.execute("SELECT name FROM sqlite_master WHERE name = 'alerts_recipient'").fetchone()
        db.execute(
            "INSERT INTO alerts (recipient_id, kind, flag_ids, once_key, created_at) "
            "VALUES (1, 'supervisor_overdue', '[1]', 'new-key', 6.0)"
        )
