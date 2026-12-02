import sqlite3
import threading

import pytest
from fastapi.testclient import TestClient
from test_flags import ACK, IGNORE, PADDING, flagged, supervise
from test_patients import API, add_patient, database, signed_in  # noqa: F401

from app import audit
from app.auth import store
from app.main import app


def rows(where="1 = 1"):
    with store.connect() as db:
        return [dict(r) for r in db.execute(f"SELECT * FROM audit_log WHERE {where} ORDER BY id")]


def actions(where="1 = 1"):
    return [r["action"] for r in rows(where)]


def intact():
    with store.connect() as db:
        return audit.verify(db)


def test_accounts_and_admin_commands_are_recorded_as_admin():
    store.set_role("sam@example.com", "supervisor")
    store.assign_supervisor("alice@example.com", "sam@example.com")
    store.reset_password("bob@example.com", "another-synthetic-pass-9")
    store.set_active("bob@example.com", False)
    store.set_active("bob@example.com", True)
    found = rows("actor_id IS NULL")
    assert [r["action"] for r in found[3:]] == [
        "role_changed", "supervisor_assigned", "password_reset", "account_disabled",
        "account_enabled",
    ]
    assert {r["actor_role"] for r in found} == {"admin"}
    assert actions("action = 'account_created'") == ["account_created"] * 3


def test_sign_in_sign_out_and_failures():
    client = TestClient(app)
    good = {"email": "alice@example.com", "password": "synthetic-passphrase-1"}
    client.post(f"{API}/auth/login", json={**good, "password": "wrong-password-123"})
    client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "x" * 14})
    client.post(f"{API}/auth/login", json=good)
    client.post(f"{API}/auth/logout")
    mine = actions("actor_id = (SELECT id FROM users WHERE email = 'alice@example.com')")
    assert mine == ["sign_in_failed", "sign_in", "sign_out"]
    assert len(actions("action = 'sign_in_failed'")) == 1  # An unknown email leaves no row.


def test_patient_and_note_work_is_recorded_with_the_patient():
    alice = signed_in("alice")
    patient = add_patient(alice)
    alice.get(f"{API}/patients")
    alice.get(f"{API}/patients/{patient}")
    note = alice.post(
        f"{API}/patients/{patient}/notes", json={"session_date": "2026-12-01", "content": "Synthetic."}
    ).json()
    alice.get(f"{API}/patients/{patient}/notes")
    alice.post(
        f"{API}/patients/{patient}/notes/{note['id']}/mark",
        json={"reason": "duplicate", "explanation": "Synthetic."},
    )
    got = actions("action != 'sign_in' AND actor_role = 'clinician'")
    assert got == ["patient_created", "patients_listed", "patient_opened", "note_created",
                   "notes_read", "note_marked"]
    assert {r["patient_id"] for r in rows("target_type IN ('patient', 'note')")} == {patient}


def test_the_ten_second_checks_write_nothing():
    supervise()
    alice, _, _, flag = flagged()
    alice.post(f"{flag}/ignore", json=IGNORE)
    sam = signed_in("sam")
    sam.get(f"{API}/escalations")
    before = len(rows())
    for _ in range(5):
        for client, path in ((alice, "/flags"), (alice, "/alerts"), (alice, "/working-hours"),
                             (sam, "/alerts"), (sam, "/escalations"), (sam, "/flags")):
            assert client.get(API + path).status_code == 200
    assert len(rows()) == before


def test_flag_responses_and_supervisor_views_are_recorded_once():
    supervise()
    alice, _, note, flag = flagged()
    alice.post(f"{flag}/ignore", json=IGNORE)
    sam = signed_in("sam")
    for _ in range(3):
        sam.get(f"{API}/escalations")
    sam.get(f"{API}/escalations/{note['flag_id']}")
    assert actions("action = 'flag_seen_by_supervisor'") == ["flag_seen_by_supervisor"]
    alice.post(f"{flag}/acknowledge", json=ACK)  # A late action.
    sam.post(f"{API}/escalations/{note['flag_id']}/decision",
             json={"decision": "reopen", "detail": "Synthetic."})
    alice.post(f"{flag}/acknowledge", json=ACK)
    flagged_actions = actions("action LIKE 'flag_%'")
    assert flagged_actions == ["flag_ignored", "flag_seen_by_supervisor", "flag_late_action",
                               "flag_decision_reopen", "flag_acknowledged"]
    assert rows("action = 'flag_decision_reopen'")[0]["actor_role"] == "supervisor"


def test_attempts_on_other_peoples_records_are_recorded_once_each():
    alice = signed_in("alice")
    patient = add_patient(alice)
    bob = signed_in("bob")
    for _ in range(3):
        bob.get(f"{API}/patients/{patient}")
        bob.get(f"{API}/patients/{patient}/notes")
    bob.post(f"{API}/patients/{patient}/notes/1/mark", json={"reason": "duplicate", "explanation": "x"})
    bob.post(f"{API}/flags/99/ignore", json=IGNORE)
    denied = rows("action = 'access_denied'")
    assert [(r["target_type"], r["target_id"]) for r in denied] == [
        ("patient", patient), ("note", 1), ("flag", 99)]
    assert {r["actor_id"] for r in denied} == {2}


def test_no_note_text_name_or_reason_reaches_the_log():
    supervise()
    alice, _, note, flag = flagged()
    alice.post(f"{flag}/ignore", json={"reason": "other", "detail": "secret-reason-text"})
    signed_in("sam").get(f"{API}/escalations")
    everything = " ".join(str(v) for r in rows() for v in r.values())
    for text in ("zztest", PADDING.strip(), "secret-reason-text", "Synthetic Person", "synthetic-passphrase"):
        assert text not in everything


def test_the_log_cannot_be_changed_and_a_clean_chain_verifies():
    flagged()
    assert intact()[1] is None and intact()[0] > 5
    for statement in ("UPDATE audit_log SET action = 'x'", "DELETE FROM audit_log",
                      "INSERT OR REPLACE INTO audit_log SELECT * FROM audit_log"):
        with pytest.raises(sqlite3.IntegrityError), store.connect() as db:
            db.execute(statement)


@pytest.mark.parametrize("tamper", ["edit", "remove", "insert"])
def test_tampering_with_the_file_is_detected(tamper):
    flagged()
    total = intact()[0]
    with store.connect() as db:  # Someone with the file removes the protection first.
        for trigger in ("audit_no_update", "audit_no_delete", "audit_no_replace"):
            db.execute(f"DROP TRIGGER {trigger}")
        if tamper == "edit":
            db.execute("UPDATE audit_log SET action = 'sign_out' WHERE id = 3")
        elif tamper == "remove":
            db.execute("DELETE FROM audit_log WHERE id = 3")
        else:
            db.execute("INSERT INTO audit_log (at, actor_role, action, prev_hash, hash) "
                       "VALUES (1, 'admin', 'sign_in', 'a', 'b')")
    count, broken = intact()
    assert broken is not None
    assert broken == (4 if tamper == "remove" else 3 if tamper == "edit" else total + 1)


def test_simultaneous_writers_keep_one_unbroken_chain():
    errors = []

    def work(name):
        try:
            for _ in range(15):
                audit.log(1, "patients_listed")
        except Exception as error:  # noqa: BLE001
            errors.append(error)

    threads = [threading.Thread(target=work, args=(n,)) for n in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert errors == []
    assert intact()[1] is None
    assert len(actions("action = 'patients_listed'")) == 60


def test_when_the_log_cannot_be_written_nothing_happens_or_is_shown(monkeypatch):
    alice = signed_in("alice")
    patient = add_patient(alice)
    alice.post(f"{API}/patients/{patient}/notes",
               json={"session_date": "2026-12-01", "content": "Synthetic secret."})

    def broken(*args, **kwargs):
        raise audit.AuditError("synthetic failure")

    quiet = TestClient(app, raise_server_exceptions=False, cookies=alice.cookies)
    with monkeypatch.context() as patched:  # Only this change is undone afterwards.
        patched.setattr(audit, "record", broken)
        opened = quiet.get(f"{API}/patients/{patient}")
        assert opened.status_code == 503 and "Synthetic" not in opened.text
        notes = quiet.get(f"{API}/patients/{patient}/notes")
        assert notes.status_code == 503 and "secret" not in notes.text
        created = quiet.post(f"{API}/patients", json={"full_name": "Never Saved"})
        assert created.status_code == 503
        lost = {"session_date": "2026-12-01", "content": "Lost"}
        assert quiet.post(f"{API}/patients/{patient}/notes", json=lost).status_code == 503
    assert [p["full_name"] for p in alice.get(f"{API}/patients").json()] == ["Synthetic Person"]
    assert len(alice.get(f"{API}/patients/{patient}/notes").json()) == 1


def test_a_database_made_before_the_log_gains_it_and_keeps_working(tmp_path, monkeypatch):
    from app.core.config import get_settings

    path = str(tmp_path / "old.db")
    monkeypatch.setattr(get_settings(), "database_path", path)
    store.init_db()
    with store.connect() as db:
        db.execute("DROP TABLE audit_log")
    store.init_db()
    store.init_db()
    store.create_user("late@example.com", "Late", "synthetic-passphrase-1")
    assert actions() == ["account_created"] and intact()[1] is None
