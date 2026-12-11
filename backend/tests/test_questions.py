import json
import sqlite3

import pytest
from fastapi.testclient import TestClient
from test_audit import actions, intact
from test_patients import API, add_patient, database, signed_in  # noqa: F401

from app.core.config import get_settings
from app.engine import checklists, questions
from app.engine.checklists import ChecklistError
from app.main import app

DAY = 86400
TEXT = "Synthetic: client stopped sleeping well and lost interest."


@pytest.fixture
def clock(monkeypatch):
    current = [1_800_000_000.0]
    monkeypatch.setattr("app.clinical.ledger.now", lambda: current[0])
    return current


def note(client, patient, date="2026-12-01"):
    return client.post(f"{API}/patients/{patient}/notes", json={"session_date": date, "content": TEXT}).json()["id"]


def finding(client, patient, n, label, presence="present", quote="stopped sleeping well"):
    r = client.post(f"{API}/patients/{patient}/notes/{n}/findings",
                    json={"label": label, "presence": presence, "quote": quote})
    assert r.status_code == 201
    return r.json()


def refresh(client, patient):
    r = client.post(f"{API}/patients/{patient}/questions/refresh")
    assert r.status_code == 200
    return r.json()


def open_questions(client, patient, **params):
    return client.get(f"{API}/patients/{patient}/questions", params=params).json()


def by_bank(client, patient, bank_id):
    return next(q for q in open_questions(client, patient, open_only=False) if q["bank_id"] == bank_id)


def event(client, patient, qid, name, **extra):
    return client.post(f"{API}/patients/{patient}/questions/{qid}/events", json={"event": name, **extra})


def test_signed_out_is_refused():
    c = TestClient(app)
    assert c.get(f"{API}/patients/1/questions").status_code == 401
    assert c.get(f"{API}/patients/1/next-session").status_code == 401
    assert c.post(f"{API}/patients/1/questions/refresh").status_code == 401


def test_refresh_raises_once_and_is_repeatable(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    first = refresh(alice, p)
    assert first["raised"] == 5 and first["closed"] == 0  # not the conflict one: nothing conflicts yet
    assert refresh(alice, p) == {"raised": 0, "closed": 0}
    assert {q["state"] for q in open_questions(alice, p)} == {"raised"}
    assert "question_raised" in actions() and intact()


def test_a_question_closes_itself_when_findings_settle_it(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    refresh(alice, p)
    n = note(alice, p)
    finding(alice, p, n, "zztest.one")  # sets criterion c1; sync runs after the finding is saved
    assert by_bank(alice, p, "zzq-one")["state"] == "answered"
    assert by_bank(alice, p, "zzq-two")["state"] == "raised"
    assert by_bank(alice, p, "zzq-safety")["state"] == "raised"  # safety questions never self-close


def test_conflict_question_is_raised_then_closes(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    n = note(alice, p)
    finding(alice, p, n, "zztest.four")
    finding(alice, p, n, "zztest.four_b", "absent")
    assert by_bank(alice, p, "zzq-four-conflict")["state"] == "raised"
    n2 = note(alice, p, "2026-12-08")
    finding(alice, p, n2, "zztest.four", "absent")
    assert by_bank(alice, p, "zzq-four-conflict")["state"] == "answered"


def test_lifecycle_rules(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    refresh(alice, p)
    q = by_bank(alice, p, "zzq-two")["id"]
    assert event(alice, p, q, "asked").status_code == 201
    assert event(alice, p, q, "dropped").status_code == 422  # a reason is needed
    parked = event(alice, p, q, "parked", reason="Revisit after next session.", revisit_on="2026-12-20")
    assert parked.status_code == 201 and parked.json()["revisit_on"] == "2026-12-20"
    assert event(alice, p, q, "resumed").status_code == 201
    assert event(alice, p, q, "answered").status_code == 201
    assert event(alice, p, q, "asked").status_code == 409  # final
    assert event(alice, p, q, "answered", revisit_on="2026-12-20").status_code == 422
    assert [e["event"] for e in alice.get(f"{API}/patients/{p}/questions/{q}/history").json()] == [
        "raised", "asked", "parked", "resumed", "answered"]
    assert "question_changed" in actions()


def test_safety_cannot_be_parked_or_dropped(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    refresh(alice, p)
    q = by_bank(alice, p, "zzq-safety")["id"]
    assert event(alice, p, q, "parked", reason="Later.").status_code == 409
    assert event(alice, p, q, "dropped", reason="Not needed.").status_code == 409
    assert event(alice, p, q, "not_relevant", reason="Raised in error.").status_code == 201


def test_not_relevant_is_not_raised_again(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    refresh(alice, p)
    q = by_bank(alice, p, "zzq-two")["id"]
    event(alice, p, q, "not_relevant", reason="Does not apply here.")
    assert refresh(alice, p)["raised"] == 0
    assert all(x["bank_id"] != "zzq-two" for x in open_questions(alice, p))


def test_answer_can_link_only_a_usable_note_of_the_same_patient(clock):
    alice = signed_in("alice")
    p, other = add_patient(alice), add_patient(alice)
    refresh(alice, p)
    q = by_bank(alice, p, "zzq-reflect")["id"]
    assert event(alice, p, q, "answered", note_id=note(alice, other)).status_code == 422
    mine = note(alice, p)
    alice.post(f"{API}/patients/{p}/notes/{mine}/mark", json={"reason": "wrong_patient", "explanation": "Synthetic mistake."})
    assert event(alice, p, q, "answered", note_id=mine).status_code == 422
    assert event(alice, p, q, "answered", note_id=note(alice, p)).status_code == 201


def test_next_session_list_is_ordered_capped_and_ages(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    refresh(alice, p)
    clock[0] += 3 * DAY  # three days pass; nothing was asked
    got = alice.get(f"{API}/patients/{p}/next-session", params={"limit": 3}).json()
    assert [i["category"] for i in got["items"]] == ["safety", "diagnostic", "diagnostic"]
    assert got["held_back"] == 2 and all(i["age_days"] == 3 for i in got["items"])
    assert alice.get(f"{API}/patients/{p}/next-session", params={"limit": 8}).status_code == 422
    assert len(alice.get(f"{API}/patients/{p}/next-session").json()["items"]) == 5  # default cap 6; only 5 exist


def test_parked_questions_return_on_their_date(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    refresh(alice, p)
    q = by_bank(alice, p, "zzq-reflect")["id"]
    event(alice, p, q, "parked", reason="Next month.", revisit_on="2027-01-20")  # clock is 2027-01-15 Nairobi
    ids = lambda: [i["id"] for i in alice.get(f"{API}/patients/{p}/next-session", params={"limit": 7}).json()["items"]]  # noqa: E731
    assert q not in ids()
    assert alice.get(f"{API}/patients/{p}/next-session").json()["parked"] == 1
    clock[0] += 6 * DAY
    assert q in ids()


def test_only_the_owner_can_use_the_ledger(clock):
    alice, bob = signed_in("alice"), signed_in("bob")
    p = add_patient(alice)
    refresh(alice, p)
    q = open_questions(alice, p)[0]["id"]
    assert bob.get(f"{API}/patients/{p}/questions").status_code == 404
    assert bob.get(f"{API}/patients/{p}/next-session").status_code == 404
    assert bob.post(f"{API}/patients/{p}/questions/refresh").status_code == 404
    assert bob.post(f"{API}/patients/{p}/questions", json={"bank_id": "zzq-one"}).status_code == 404
    assert event(bob, p, q, "asked").status_code == 404
    assert bob.get(f"{API}/patients/{p}/questions/{q}/history").status_code == 404
    assert event(alice, p, q, "asked", ).status_code == 201
    evil = {"Origin": "https://evil.example"}
    assert alice.post(f"{API}/patients/{p}/questions/refresh", headers=evil).status_code == 403


def test_manual_raise_only_from_the_bank(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    ok = alice.post(f"{API}/patients/{p}/questions", json={"bank_id": "zzq-one"})
    assert ok.status_code == 201 and ok.json()["source"] == "clinician" and ok.json()["approved"] is False
    assert alice.post(f"{API}/patients/{p}/questions", json={"bank_id": "my own words"}).status_code == 422
    assert alice.post(f"{API}/patients/{p}/questions", json={"bank_id": "zzq-one", "text": "x"}).status_code == 422


def test_ledger_rows_cannot_be_changed_or_deleted(clock):
    alice = signed_in("alice")
    p = add_patient(alice)
    refresh(alice, p)
    from app.auth import store
    with store.connect() as db:
        for sql in ("UPDATE questions SET text = 'x'", "DELETE FROM questions",
                    "UPDATE question_events SET event = 'dropped'", "DELETE FROM question_events"):
            with pytest.raises(sqlite3.DatabaseError):
                db.execute(sql)


def test_bank_validation_and_approval(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "questions_dir", str(tmp_path))
    lists = checklists.load_all()
    good = {"id": "b", "title": "t", "version": "1", "questions": [
        {"id": "q1", "text": "Why?", "category": "reflection", "trigger": {"kind": "always"}}]}
    path = tmp_path / "b.json"
    path.write_text(json.dumps(good), "utf-8")
    assert questions.load_all(lists)[0]["approved_by"] is None
    bads = [
        {**good, "questions": [{**good["questions"][0], "category": "other"}]},
        {**good, "questions": [{**good["questions"][0], "trigger": {"kind": "criterion_unknown", "checklist": "nope", "criterion": "c1"}}]},
        {**good, "questions": [{**good["questions"][0], "trigger": {"kind": "criterion_unknown", "checklist": "zztest-alpha-dsm", "criterion": "zz"}}]},
        {**good, "questions": [{**good["questions"][0], "trigger": {"kind": "always", "extra": 1}}]},
        {**good, "questions": [{**good["questions"][0], "text": "x" * 301}]},
        {**good, "extra": 1},
        {**good, "questions": good["questions"] * 2},
    ]
    for bad in bads:
        path.write_text(json.dumps(bad), "utf-8")
        with pytest.raises(ChecklistError):
            questions.load_all(lists)
