import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.auth import store
from app.core.config import get_settings
from app.main import app

PASSWORD = "synthetic-passphrase-1"
API = "/api/v1"


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "database_path", str(tmp_path / "test.db"))
    with TestClient(app):  # Runs start-up, which creates the tables.
        for name in ("alice", "bob", "sam"):
            store.create_user(f"{name}@example.com", name.title(), PASSWORD)
        yield


def signed_in(name):
    client = TestClient(app)
    body = {"email": f"{name}@example.com", "password": PASSWORD}
    assert client.post(f"{API}/auth/login", json=body).status_code == 200
    return client


def add_patient(client):
    response = client.post(f"{API}/patients", json={"full_name": "Synthetic Person"})
    assert response.status_code == 201
    return response.json()["id"]


NOTE = {"session_date": "2026-12-01", "content": "Synthetic note."}


def test_signed_out_requests_are_refused():
    client = TestClient(app)
    assert client.get(f"{API}/patients").status_code == 401
    assert client.post(f"{API}/patients", json={"full_name": "X"}).status_code == 401
    assert client.get(f"{API}/patients/1/notes").status_code == 401
    assert client.post(f"{API}/patients/1/notes", json=NOTE).status_code == 401


def test_owner_can_save_and_read_a_short_note():
    alice = signed_in("alice")
    patient = add_patient(alice)
    saved = alice.post(f"{API}/patients/{patient}/notes", json={**NOTE, "content": "Low."})
    assert saved.status_code == 201
    assert saved.headers["cache-control"] == "no-store"
    assert alice.get(f"{API}/patients/{patient}/notes").json() == [saved.json()]


def test_another_clinician_and_a_supervisor_are_refused():
    store.set_role("sam@example.com", "supervisor")
    store.assign_supervisor("alice@example.com", "sam@example.com")
    alice = signed_in("alice")
    patient = add_patient(alice)
    alice.post(f"{API}/patients/{patient}/notes", json=NOTE)
    for name in ("bob", "sam"):
        other = signed_in(name)
        assert other.get(f"{API}/patients").json() == []
        assert other.get(f"{API}/patients/{patient}").status_code == 404
        assert other.get(f"{API}/patients/{patient}/notes").status_code == 404
        assert other.post(f"{API}/patients/{patient}/notes", json=NOTE).status_code == 404
    assert len(alice.get(f"{API}/patients/{patient}/notes").json()) == 1


def test_owner_cannot_be_chosen_by_the_browser():
    alice = signed_in("alice")
    response = alice.post(f"{API}/patients", json={"full_name": "X", "clinician_id": 2})
    assert response.status_code == 422


def test_blank_input_and_other_websites_are_refused():
    alice = signed_in("alice")
    patient = add_patient(alice)
    url = f"{API}/patients/{patient}/notes"
    assert alice.post(url, json={**NOTE, "content": "   "}).status_code == 422
    assert alice.post(url, json=NOTE, headers={"Origin": "https://evil.example"}).status_code == 403
    assert alice.get(url).json() == []


def test_notes_cannot_be_changed_or_deleted():
    alice = signed_in("alice")
    patient = add_patient(alice)
    alice.post(f"{API}/patients/{patient}/notes", json=NOTE)
    for statement in ("UPDATE notes SET content = 'x'", "DELETE FROM notes"):
        with pytest.raises(sqlite3.IntegrityError), store.connect() as db:
            db.execute(statement)


def test_supervisor_rules():
    with pytest.raises(ValueError):
        store.assign_supervisor("alice@example.com", "bob@example.com")
    store.set_role("sam@example.com", "supervisor")
    with pytest.raises(ValueError):
        store.assign_supervisor("sam@example.com", "sam@example.com")
    store.assign_supervisor("alice@example.com", "sam@example.com")
    with pytest.raises(ValueError):
        store.set_role("sam@example.com", "clinician")


def test_old_database_gains_roles_without_losing_accounts(tmp_path, monkeypatch):
    path = str(tmp_path / "old.db")
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, "
        "full_name TEXT NOT NULL, password_hash TEXT NOT NULL, "
        "is_active INTEGER NOT NULL DEFAULT 1, created_at REAL NOT NULL)"
    )
    old.execute("INSERT INTO users VALUES (1, 'old@example.com', 'Old', 'x', 1, 0)")
    old.commit()
    old.close()
    monkeypatch.setattr(get_settings(), "database_path", path)
    store.init_db()
    store.init_db()
    with store.connect() as db:
        row = db.execute("SELECT * FROM users").fetchone()
    assert (row["email"], row["role"], row["supervisor_id"]) == ("old@example.com", "clinician", None)


WRONG = {"reason": "wrong_patient", "explanation": "Synthetic: belongs to another record."}


def add_note(client, patient):
    response = client.post(f"{API}/patients/{patient}/notes", json=NOTE)
    assert response.status_code == 201
    return response.json()


def test_author_marks_a_note_and_the_original_stays():
    alice = signed_in("alice")
    patient = add_patient(alice)
    note = add_note(alice, patient)
    url = f"{API}/patients/{patient}/notes/{note['id']}/mark"
    marked = alice.post(url, json=WRONG)
    assert marked.status_code == 201
    assert marked.json()["content"] == note["content"]
    assert marked.json()["mark"]["reason"] == "wrong_patient"
    assert marked.json()["mark"]["author_id"] == note["author_id"]
    assert alice.post(url, json={**WRONG, "reason": "duplicate"}).status_code == 409
    assert alice.get(f"{API}/patients/{patient}/notes").json() == [marked.json()]


def test_others_cannot_mark_a_note():
    store.set_role("sam@example.com", "supervisor")
    store.assign_supervisor("alice@example.com", "sam@example.com")
    alice = signed_in("alice")
    patient = add_patient(alice)
    url = f"{API}/patients/{patient}/notes/{add_note(alice, patient)['id']}/mark"
    assert TestClient(app).post(url, json=WRONG).status_code == 401
    for name in ("bob", "sam"):
        assert signed_in(name).post(url, json=WRONG).status_code == 404
    evil = {"Origin": "https://evil.example"}
    assert alice.post(url, json=WRONG, headers=evil).status_code == 403
    assert alice.get(f"{API}/patients/{patient}/notes").json()[0]["mark"] is None


def test_patient_owner_who_is_not_the_author_cannot_mark():
    alice = signed_in("alice")
    patient = add_patient(alice)
    with store.connect() as db:  # No endpoint allows this yet; set it up directly.
        note = db.execute(
            "INSERT INTO notes (patient_id, author_id, session_date, title, content, created_at) "
            "SELECT ?, id, '2026-12-01', 'T', 'Synthetic.', 0 FROM users "
            "WHERE email = 'bob@example.com' RETURNING id",
            (patient,),
        ).fetchall()[0]["id"]
    url = f"{API}/patients/{patient}/notes/{note}/mark"
    assert alice.post(url, json=WRONG).status_code == 403


def test_mark_needs_a_valid_reason_explanation_and_matching_patient():
    alice = signed_in("alice")
    first, second = add_patient(alice), add_patient(alice)
    note = add_note(alice, first)["id"]
    url = f"{API}/patients/{first}/notes/{note}/mark"
    for body in ({**WRONG, "reason": "other"}, {**WRONG, "explanation": "  "}, {}):
        assert alice.post(url, json=body).status_code == 422
    mismatched = f"{API}/patients/{second}/notes/{note}/mark"
    assert alice.post(mismatched, json=WRONG).status_code == 404


def test_notes_and_marks_cannot_be_overwritten():
    alice = signed_in("alice")
    patient = add_patient(alice)
    note = add_note(alice, patient)["id"]
    alice.post(f"{API}/patients/{patient}/notes/{note}/mark", json=WRONG)
    for statement in (
        "INSERT OR REPLACE INTO notes SELECT id, patient_id, author_id, session_date, title, "
        "'x', created_at FROM notes",
        "INSERT OR REPLACE INTO note_marks SELECT note_id, author_id, 'duplicate', 'x', "
        "created_at FROM note_marks",
        "UPDATE note_marks SET explanation = 'x'",
        "DELETE FROM note_marks",
    ):
        with pytest.raises(sqlite3.IntegrityError), store.connect() as db:
            db.execute(statement)


def test_sign_in_and_me_report_the_role():
    store.set_role("sam@example.com", "supervisor")
    for name, role in (("alice", "clinician"), ("sam", "supervisor")):
        client = TestClient(app)
        body = {"email": f"{name}@example.com", "password": PASSWORD}
        assert client.post(f"{API}/auth/login", json=body).json()["role"] == role
        assert client.get(f"{API}/auth/me").json()["role"] == role
