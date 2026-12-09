import sqlite3
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from test_audit import actions, intact
from test_patients import API, add_patient, database, signed_in  # noqa: F401

from app.auth import store
from app.main import app


def iso(day, clock):
    return f"2026-12-{day:02d}T{clock}:00+03:00"


def epoch(day, clock):
    return datetime.fromisoformat(iso(day, clock)).timestamp()


@pytest.fixture
def clock(monkeypatch):
    current = [epoch(1, "10:00")]
    monkeypatch.setattr("app.clinical.diary.now", lambda: current[0])
    return current


def book(client, patient, day=3, clock="09:00", minutes=45, **extra):
    body = {"patient_id": patient, "starts_at": iso(day, clock), "minutes": minutes, **extra}
    return client.post(f"{API}/appointments", json=body)


def listing(client, start=1, end=30, **params):
    window = {"start": iso(start, "00:00"), "end": f"2026-12-{end:02d}T23:00:00+03:00", **params}
    return client.get(f"{API}/appointments", params=window)


def event(client, appointment, name, **extra):
    return client.post(f"{API}/appointments/{appointment}/events", json={"event": name, **extra})


def test_signed_out_requests_are_refused(clock):
    client = TestClient(app)
    assert listing(client).status_code == 401
    assert book(client, 1).status_code == 401


def test_booking_and_listing(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    made = book(alice, patient)
    assert made.status_code == 201
    [first] = made.json()
    assert first["status"] == "scheduled" and first["kind"] == "follow_up"
    assert first["starts_at"].startswith("2026-12-03T06:00:00")  # 09:00 Nairobi is 06:00 UTC
    assert first["after_hours"] is False
    assert [a["id"] for a in listing(alice).json()] == [first["id"]]
    assert listing(alice, patient_id=patient + 1).json() == []


def test_after_hours_is_flagged_but_allowed(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    [late] = book(alice, patient, clock="16:30", minutes=60).json()  # Ends 17:30; default finish 17:00.
    assert late["after_hours"] is True


def test_times_need_a_time_zone_and_sane_length(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    naive = {"patient_id": patient, "starts_at": "2026-12-03T09:00:00", "minutes": 45}
    assert alice.post(f"{API}/appointments", json=naive).status_code == 422
    assert book(alice, patient, minutes=2).status_code == 422
    assert book(alice, patient, minutes=1000).status_code == 422
    assert alice.post(f"{API}/appointments", json={**naive, "starts_at": iso(3, "09:00"), "owner": 9}).status_code == 422
    assert listing(alice, start=1, end=30).status_code == 200
    assert alice.get(f"{API}/appointments", params={"start": "2026-12-01T00:00:00", "end": "2026-12-02T00:00:00"}).status_code == 422


def test_only_the_owner_can_see_or_change(clock):
    alice, bob = signed_in("alice"), signed_in("bob")
    patient = add_patient(alice)
    [mine] = book(alice, patient).json()
    assert book(bob, patient).status_code == 404
    assert event(bob, mine["id"], "cancelled").status_code == 404
    assert bob.get(f"{API}/appointments/{mine['id']}/history").status_code == 404
    assert listing(bob).json() == []
    assert event(alice, mine["id"] + 99, "cancelled").status_code == 404
    assert "access_denied" in actions()


def test_overlaps_are_refused_but_back_to_back_is_fine(clock):
    alice = signed_in("alice")
    one, two = add_patient(alice), add_patient(alice)
    assert book(alice, one, clock="09:00", minutes=60).status_code == 201
    clash = book(alice, two, clock="09:30", minutes=30)
    assert clash.status_code == 409 and "another appointment" in clash.json()["detail"]
    assert "group" in clash.json()["detail"]
    assert book(alice, two, clock="10:00", minutes=30).status_code == 201  # Starts as the first ends.
    assert book(alice, two, clock="08:30", minutes=30).status_code == 201  # Ends as the first starts.


def test_group_sessions_may_overlap_with_an_explanation(clock):
    alice = signed_in("alice")
    one, two = add_patient(alice), add_patient(alice)
    assert book(alice, one).status_code == 201
    assert book(alice, two, is_group=True).status_code == 422  # No explanation.
    assert book(alice, two, is_group=True, group_note="   ").status_code == 422
    assert book(alice, two, is_group=False, group_note="Why?").status_code == 422
    made = book(alice, two, is_group=True, group_note="Family session with both parents")
    assert made.status_code == 201
    assert made.json()[0]["is_group"] and made.json()[0]["group_note"].startswith("Family")


def test_one_patient_cannot_be_in_two_places_even_in_a_group(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    assert book(alice, patient).status_code == 201
    again = book(alice, patient, clock="09:15", is_group=True, group_note="Group session")
    assert again.status_code == 409 and "This patient" in again.json()["detail"]


def test_repeat_weekly_books_every_week_in_one_series(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    made = book(alice, patient, repeat_weeks=4).json()
    assert len(made) == 4 and len({a["series_id"] for a in made}) == 1
    starts = [datetime.fromisoformat(a["starts_at"].replace("Z", "+00:00")) for a in made]
    assert [(b - a).days for a, b in zip(starts, starts[1:])] == [7, 7, 7]
    assert all(a["starts_at"][11:16] == "06:00" for a in made)  # Same Nairobi time every week.
    assert actions().count("appointment_created") == 4
    single = book(alice, patient, day=20).json()[0]
    assert single["series_id"] is None


def test_repeat_weekly_is_all_or_nothing(clock):
    alice = signed_in("alice")
    one, two = add_patient(alice), add_patient(alice)
    assert book(alice, one, day=17, clock="09:00").status_code == 201  # Blocks the third week.
    clash = book(alice, two, day=3, clock="09:00", repeat_weeks=3)
    assert clash.status_code == 409 and "Thu 17 Dec" in clash.json()["detail"]
    assert [a["patient_id"] for a in listing(alice).json()] == [one]  # Nothing from the series.


def test_dates_far_away_are_refused(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    assert book(alice, patient, day=1).status_code == 201  # Today.
    too_far_back = {"patient_id": patient, "starts_at": "2026-09-01T09:00:00+03:00", "minutes": 30}
    assert alice.post(f"{API}/appointments", json=too_far_back).status_code == 422
    too_far_ahead = {**too_far_back, "starts_at": "2028-01-01T09:00:00+03:00"}
    assert alice.post(f"{API}/appointments", json=too_far_ahead).status_code == 422
    assert book(alice, patient, day=25, repeat_weeks=26).status_code == 201  # About six months.


def test_moving_keeps_the_length_and_checks_clashes(clock):
    alice = signed_in("alice")
    one, two = add_patient(alice), add_patient(alice)
    [first] = book(alice, one, clock="09:00", minutes=45).json()
    [second] = book(alice, two, clock="11:00", minutes=30).json()
    moved = event(alice, first["id"], "moved", starts_at=iso(4, "14:00"))
    assert moved.status_code == 201
    assert moved.json()["starts_at"].startswith("2026-12-04T11:00") and moved.json()["status"] == "scheduled"
    seconds = (datetime.fromisoformat(moved.json()["ends_at"]) - datetime.fromisoformat(moved.json()["starts_at"])).seconds
    assert seconds == 45 * 60
    into_clash = event(alice, second["id"], "moved", starts_at=iso(4, "14:30"))
    assert into_clash.status_code == 409
    assert event(alice, first["id"], "moved").status_code == 422  # No new time.
    assert event(alice, first["id"], "cancelled", starts_at=iso(5, "09:00")).status_code == 422
    history = alice.get(f"{API}/appointments/{first['id']}/history").json()
    assert [h["event"] for h in history] == ["scheduled", "moved"]
    assert history[0]["starts_at"].startswith("2026-12-03T06:00")  # The old time is still there.


def test_attended_needs_the_time_to_have_passed(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    [appointment] = book(alice, patient, day=3, clock="09:00").json()
    early = event(alice, appointment["id"], "attended")
    assert early.status_code == 409 and "not started" in early.json()["detail"]
    clock[0] = epoch(3, "09:05")
    done = event(alice, appointment["id"], "attended")
    assert done.status_code == 201 and done.json()["status"] == "attended"
    assert event(alice, appointment["id"], "attended").status_code == 409  # Already so.
    assert event(alice, appointment["id"], "moved", starts_at=iso(5, "09:00")).status_code == 409


def test_corrections_need_a_reason_and_cancelled_is_final(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    [appointment] = book(alice, patient, day=2, clock="09:00").json()
    clock[0] = epoch(2, "12:00")
    assert event(alice, appointment["id"], "no_show").status_code == 201
    assert event(alice, appointment["id"], "attended").status_code == 422  # Needs a reason.
    fixed = event(alice, appointment["id"], "attended", reason="Arrived late, wrongly marked absent")
    assert fixed.status_code == 201 and fixed.json()["status"] == "attended"
    assert event(alice, appointment["id"], "cancelled", reason="Entered by mistake").status_code == 201
    assert event(alice, appointment["id"], "attended", reason="Oops").status_code == 409
    assert event(alice, appointment["id"], "cancelled", reason="x").status_code == 409
    history = alice.get(f"{API}/appointments/{appointment['id']}/history").json()
    assert [h["event"] for h in history] == ["scheduled", "no_show", "attended", "cancelled"]
    assert history[2]["reason"].startswith("Arrived late")


def test_a_cancelled_slot_can_be_booked_again(clock):
    alice = signed_in("alice")
    one, two = add_patient(alice), add_patient(alice)
    [first] = book(alice, one).json()
    assert event(alice, first["id"], "cancelled").status_code == 201
    assert book(alice, two).status_code == 201


def test_appointments_and_history_cannot_be_changed_or_deleted(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    book(alice, patient)
    statements = (
        "UPDATE appointments SET kind = 'first'", "DELETE FROM appointments",
        "UPDATE appointment_events SET event = 'attended'", "DELETE FROM appointment_events",
        "INSERT OR REPLACE INTO appointments (id, patient_id, clinician_id, kind, is_group, created_at) "
        "VALUES (1, 1, 1, 'first', 0, 0)",
        "INSERT OR REPLACE INTO appointment_events (id, appointment_id, event, starts_at, ends_at, actor_id, "
        "created_at) VALUES (1, 1, 'attended', 1, 2, 1, 0)",
    )
    for statement in statements:
        with pytest.raises(sqlite3.IntegrityError), store.connect() as db:
            db.execute(statement)


def test_the_diary_is_in_the_audit_log(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    [appointment] = book(alice, patient).json()
    listing(alice)
    event(alice, appointment["id"], "cancelled")
    alice.get(f"{API}/appointments/{appointment['id']}/history")
    log = actions()
    assert {"appointment_created", "appointment_changed", "diary_viewed"} <= set(log)
    assert log.count("diary_viewed") == 2
    assert intact() == (len(log), None)


def test_no_text_in_the_audit_rows_for_the_diary(clock):
    alice = signed_in("alice")
    patient = add_patient(alice)
    book(alice, patient, is_group=True, group_note="Sensitive explanation text")
    with store.connect() as db:
        dump = " ".join(str(tuple(r)) for r in db.execute("SELECT * FROM audit_log"))
    assert "Sensitive" not in dump and "Synthetic" not in dump
