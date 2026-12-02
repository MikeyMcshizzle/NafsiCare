import sqlite3

import pytest
from fastapi.testclient import TestClient
from test_patients import API, add_patient, database, signed_in  # noqa: F401

from app.auth import store
from app.clinical import flags
from app.main import app

IGNORE = {"reason": "false_match", "detail": "Synthetic reason."}
ACK = {"action": "Synthetic action."}
CLOSE = {"decision": "close", "detail": "Synthetic decision."}
PADDING = "synthetic " * 40


def supervise():
    store.set_role("sam@example.com", "supervisor")
    store.assign_supervisor("alice@example.com", "sam@example.com")


def flagged():
    alice = signed_in("alice")
    url = f"{API}/patients/{add_patient(alice)}/notes"
    body = {"session_date": "2026-12-01", "content": PADDING + "zztest suicide " + PADDING}
    note = alice.post(url, json=body).json()
    return alice, url, note, f"{API}/flags/{note['flag_id']}"


def events(response):
    return [e["event"] for e in response.json()["events"]]


def test_only_a_match_raises_a_flag():
    alice, url, _, flag = flagged()
    clean = alice.post(url, json={"session_date": "2026-12-01", "content": "Synthetic."})
    assert clean.json()["flag_id"] is None
    assert [f["status"] for f in alice.get(f"{API}/flags").json()] == ["open"]
    assert events(alice.get(flag)) == ["raised"]


def test_acknowledging_needs_an_action_and_closes_once():
    alice, _, _, flag = flagged()
    assert alice.post(f"{flag}/acknowledge", json={"action": " "}).status_code == 422
    done = alice.post(f"{flag}/acknowledge", json=ACK)
    assert done.json()["status"] == "closed"
    assert alice.post(f"{flag}/acknowledge", json=ACK).status_code == 409
    assert alice.post(f"{flag}/ignore", json=IGNORE).status_code == 409


def test_ignoring_needs_a_reason_and_goes_to_the_supervisor():
    supervise()
    alice, _, note, flag = flagged()
    sam = signed_in("sam")
    item = f"{API}/escalations/{note['flag_id']}"
    assert sam.get(item).status_code == 404  # Not escalated yet.
    for body in ({}, {"reason": "false_match"}, {**IGNORE, "detail": " "}):
        assert alice.post(f"{flag}/ignore", json=body).status_code == 422
    ignored = alice.post(f"{flag}/ignore", json=IGNORE)
    assert ignored.json()["status"] == "escalated"
    assert events(ignored) == ["raised", "ignored", "escalated"]
    late = alice.post(f"{flag}/acknowledge", json=ACK)
    assert (late.json()["status"], events(late)[-1]) == ("escalated", "late_action")
    seen = sam.get(item)
    assert len(sam.get(f"{API}/escalations").json()) == 1
    passage = seen.json()["passages"][0]
    assert "zztest suicide" in passage and len(passage) <= 314
    assert "Synthetic Person" not in seen.text
    assert sam.get(f"{API}/patients/{note['patient_id']}").status_code == 404
    assert sam.post(f"{item}/decision", json=CLOSE).json()["status"] == "closed"
    assert sam.post(f"{item}/decision", json=CLOSE).status_code == 404
    assert events(alice.get(flag))[-1] == "supervisor_closed"


def test_supervisor_can_reopen():
    supervise()
    alice, _, note, flag = flagged()
    alice.post(f"{flag}/ignore", json=IGNORE)
    url = f"{API}/escalations/{note['flag_id']}/decision"
    reopened = signed_in("sam").post(url, json={**CLOSE, "decision": "reopen"})
    assert reopened.json()["status"] == "open"
    assert alice.post(f"{flag}/acknowledge", json=ACK).json()["status"] == "closed"


def test_without_a_supervisor_escalation_fails_and_stays_unresolved():
    alice, _, note, flag = flagged()
    ignored = alice.post(f"{flag}/ignore", json=IGNORE)
    assert ignored.json()["status"] == "escalation_failed"
    assert events(ignored)[-1] == "escalation_failed"
    supervise()  # A supervisor assigned later receives it.
    assert alice.get(flag).json()["status"] == "escalated"
    with store.connect() as db:  # The commands refuse this now; the screens must still cope.
        db.execute("UPDATE users SET is_active = 0 WHERE email = 'sam@example.com'")
    assert alice.get(flag).json()["status"] == "escalation_failed"
    assert alice.post(f"{flag}/acknowledge", json=ACK).json()["status"] == "closed"


def test_others_are_refused():
    supervise()
    alice, _, note, flag = flagged()
    item = f"{API}/escalations/{note['flag_id']}"
    assert TestClient(app).get(f"{API}/flags").status_code == 401
    assert TestClient(app).post(f"{item}/decision", json=CLOSE).status_code == 401
    for name in ("bob", "sam"):
        other = signed_in(name)
        assert other.get(f"{API}/flags").json() == []
        assert other.get(flag).status_code == 404
        assert other.post(f"{flag}/ignore", json=IGNORE).status_code == 404
    evil = {"Origin": "https://evil.example"}
    assert alice.post(f"{flag}/ignore", json=IGNORE, headers=evil).status_code == 403
    alice.post(f"{flag}/ignore", json=IGNORE)
    for client in (alice, signed_in("bob")):  # Nobody decides their own or a stranger's.
        assert client.post(f"{item}/decision", json=CLOSE).status_code == 404


def test_clinician_can_open_the_note_but_a_supervisor_cannot_see_where():
    supervise()
    alice, _, note, flag = flagged()
    own = alice.get(flag).json()
    assert (own["patient_id"], own["note_id"]) == (note["patient_id"], note["id"])
    alice.post(f"{flag}/ignore", json=IGNORE)
    seen = signed_in("sam").get(f"{API}/escalations/{note['flag_id']}").json()
    assert (seen["patient_id"], seen["note_id"]) == (None, None)


def test_marking_the_note_leaves_the_flag_open():
    alice, url, note, flag = flagged()
    mark = {"reason": "wrong_patient", "explanation": "Synthetic."}
    assert alice.post(f"{url}/{note['id']}/mark", json=mark).status_code == 201
    after = alice.get(flag).json()
    assert (after["status"], after["note_marked_wrong"]) == ("open", True)


def test_flags_and_log_cannot_be_rewritten():
    flagged()
    for table in ("flags", "flag_events"):
        for statement in (
            f"UPDATE {table} SET created_at = 1",
            f"DELETE FROM {table}",
            f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
        ):
            with pytest.raises(sqlite3.IntegrityError), store.connect() as db:
                db.execute(statement)


def test_a_note_is_not_saved_if_its_flag_cannot_be(monkeypatch):
    alice, url, _, _ = flagged()

    def broken(*args):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr("app.clinical.store.raise_flag", broken)
    quiet = TestClient(app, raise_server_exceptions=False, cookies=alice.cookies)
    body = {"session_date": "2026-12-01", "content": "zztest suicide"}
    assert quiet.post(url, json=body).status_code == 500
    assert len(alice.get(url).json()) == 1


def test_earlier_matches_get_one_flag_on_upgrade():
    flagged()
    with store.connect() as db:  # Simulate a database from before flags existed.
        db.execute("DROP TABLE flag_events")
        db.execute("DROP TABLE flags")
    for _ in range(2):
        with store.connect() as db:
            db.executescript(flags.SCHEMA)
    alice = signed_in("alice")
    assert [f["status"] for f in alice.get(f"{API}/flags").json()] == ["open"]


def test_a_reopened_flag_cannot_be_ignored_again():
    supervise()
    alice, _, note, flag = flagged()
    alice.post(f"{flag}/ignore", json=IGNORE)
    url = f"{API}/escalations/{note['flag_id']}/decision"
    signed_in("sam").post(url, json={"decision": "reopen", "detail": "Synthetic."})
    refused = alice.post(f"{flag}/ignore", json=IGNORE)
    assert refused.status_code == 409
    assert "cannot be ignored again" in refused.json()["detail"]
    assert alice.get(flag).json()["status"] == "open"
    assert alice.post(f"{flag}/acknowledge", json=ACK).json()["status"] == "closed"


def test_a_supervisor_with_clinicians_cannot_be_disabled():
    supervise()
    with pytest.raises(ValueError, match="Reassign"):
        store.set_active("sam@example.com", False)
    assert signed_in("sam").get(f"{API}/flags").status_code == 200  # Still active.
    store.assign_supervisor("alice@example.com", "sam@example.com")
    store.set_role("bob@example.com", "supervisor")
    store.assign_supervisor("alice@example.com", "bob@example.com")  # Reassigned.
    store.set_active("sam@example.com", False)
    store.set_active("sam@example.com", True)
