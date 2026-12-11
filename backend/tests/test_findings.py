import sqlite3

import pytest
from fastapi.testclient import TestClient
from test_audit import actions, intact
from test_patients import API, add_patient, database, signed_in  # noqa: F401

from app.auth import store
from app.main import app

TEXT = "Synthetic: client says they stopped sleeping well. Their brother drinks heavily."


def add_note(client, patient, content=TEXT, date="2026-12-01"):
    r = client.post(f"{API}/patients/{patient}/notes", json={"session_date": date, "content": content})
    assert r.status_code == 201
    return r.json()["id"]


def body(**extra):
    return {"label": "zztest.one", "presence": "present", "quote": "stopped sleeping well", **extra}


def add(client, patient, note, **extra):
    return client.post(f"{API}/patients/{patient}/notes/{note}/findings", json=body(**extra))


def test_signed_out_is_refused():
    c = TestClient(app)
    assert c.get(f"{API}/patients/1/findings").status_code == 401
    assert c.get(f"{API}/patients/1/differential").status_code == 401
    assert c.post(f"{API}/patients/1/notes/1/findings", json=body()).status_code == 401


def test_create_list_and_audit():
    alice = signed_in("alice")
    p = add_patient(alice)
    n = add_note(alice, p)
    r = add(alice, p, n)
    assert r.status_code == 201 and r.json()["source"] == "clinician" and r.json()["session_date"] == "2026-12-01"
    assert [f["id"] for f in alice.get(f"{API}/patients/{p}/findings").json()] == [r.json()["id"]]
    seen = actions()
    assert "finding_created" in seen and "findings_read" in seen
    assert intact()


def test_quote_must_be_word_for_word_and_label_known():
    alice = signed_in("alice")
    p = add_patient(alice)
    n = add_note(alice, p)
    assert add(alice, p, n, quote="never said this").status_code == 422
    assert add(alice, p, n, label="made.up").status_code == 422
    assert add(alice, p, n, quote="").status_code == 422
    assert add(alice, p, n, owner=2).status_code == 422
    assert add(alice, p, n, period_start="2026-12-05", period_end="2026-12-01").status_code == 422
    assert alice.get(f"{API}/patients/{p}/findings").json() == []


def test_only_the_owner_and_only_own_notes():
    alice, bob = signed_in("alice"), signed_in("bob")
    p, q = add_patient(alice), add_patient(alice)
    n = add_note(alice, p)
    assert add(bob, p, n).status_code == 404
    assert add(alice, q, n).status_code == 404  # note belongs to another patient
    f = add(alice, p, n).json()["id"]
    assert bob.get(f"{API}/patients/{p}/findings").status_code == 404
    assert bob.get(f"{API}/patients/{p}/differential").status_code == 404
    assert bob.post(f"{API}/patients/{p}/findings/{f}/reject", json={"reason": "Not mine."}).status_code == 404
    assert alice.post(f"{API}/patients/{p}/findings/{f}/reject", json={"reason": "Not mine."}, headers={"Origin": "https://evil.example"}).status_code == 403


def test_marked_note_takes_no_findings_and_its_findings_stop_counting():
    alice = signed_in("alice")
    p = add_patient(alice)
    n = add_note(alice, p)
    add(alice, p, n)
    m = alice.post(f"{API}/patients/{p}/notes/{n}/mark", json={"reason": "wrong_patient", "explanation": "Synthetic mistake."})
    assert m.status_code == 201
    assert add(alice, p, n).status_code == 409
    listed = alice.get(f"{API}/patients/{p}/findings").json()
    assert listed[0]["note_marked_wrong"] is True
    d = alice.get(f"{API}/patients/{p}/differential").json()
    assert d["basis"]["notes_marked_wrong"] == 1
    assert all(c["status"] == "unknown" for res in d["diagnoses"][0]["results"] for c in res["criteria"])


def test_reject_keeps_the_finding_and_works_once():
    alice = signed_in("alice")
    p = add_patient(alice)
    f = add(alice, p, add_note(alice, p)).json()["id"]
    url = f"{API}/patients/{p}/findings/{f}/reject"
    assert alice.post(url, json={"reason": "x"}).status_code == 422
    r = alice.post(url, json={"reason": "Misread the note."})
    assert r.status_code == 201 and r.json()["rejected"] and r.json()["quote"]
    assert alice.post(url, json={"reason": "Again."}).status_code == 409
    assert len(alice.get(f"{API}/patients/{p}/findings").json()) == 1
    assert "finding_rejected" in actions()


def test_findings_cannot_be_changed_or_deleted():
    alice = signed_in("alice")
    p = add_patient(alice)
    f = add(alice, p, add_note(alice, p)).json()["id"]
    alice.post(f"{API}/patients/{p}/findings/{f}/reject", json={"reason": "Misread."})
    with store.connect() as db:
        for sql in ("UPDATE findings SET label = 'x'", "DELETE FROM findings",
                    "UPDATE finding_rejections SET reason = 'x'", "DELETE FROM finding_rejections",
                    "INSERT OR REPLACE INTO findings (id, patient_id, note_id, label, presence, subject, timing, quote, source, created_by, created_at) "
                    "VALUES (1, 1, 1, 'zztest.one', 'present', 'client', 'current', 'q', 'ai', 1, 0)"):
            with pytest.raises(sqlite3.DatabaseError):
                db.execute(sql)


def test_differential_is_ordered_unranked_and_labelled_placeholder():
    alice = signed_in("alice")
    p = add_patient(alice)
    n = add_note(alice, p)
    add(alice, p, n)
    d = alice.get(f"{API}/patients/{p}/differential").json()
    [group] = d["diagnoses"]
    assert [r["checklist"]["framework"] for r in group["results"]] == ["dsm", "icd"]
    assert all(r["approved"] is False and r["checklist"]["placeholder"] for r in group["results"])
    assert d["basis"] == {"notes": 1, "notes_marked_wrong": 0, "notes_with_findings": 1, "findings": 1}
    assert "differential_viewed" in actions()
    assert not any(k in str(d).lower() for k in ("score", "probab", "percent", "rank"))
