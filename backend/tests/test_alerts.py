import time
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from test_flags import ACK, IGNORE, events, flagged, supervise
from test_patients import API, database, signed_in  # noqa: F401

from app.clinical import alerts
from app.core.config import get_settings
from app.main import app


def at(day, clock):
    return datetime.fromisoformat(f"2026-12-{day:02d}T{clock}+03:00").timestamp()


@pytest.fixture
def clock(monkeypatch):
    current = [at(1, "10:00:00")]
    for target in ("app.clinical.flags.now", "app.clinical.alerts.now"):
        monkeypatch.setattr(target, lambda: current[0])
    return current


def kinds(client):
    return [a["kind"] for a in reversed(client.get(f"{API}/alerts").json())]


def run(clock, seconds):
    clock[0] += seconds
    alerts.tick()
    alerts.tick()  # Running twice must change nothing.


def test_alert_is_immediate_then_three_reminders_then_escalation(clock):
    supervise()
    alice, _, note, flag = flagged()
    assert kinds(alice) == ["needs_response"]
    run(clock, 59)
    assert kinds(alice) == ["needs_response"]
    for count in (1, 2, 3):
        run(clock, 1 if count == 1 else 60)
        assert kinds(alice).count("reminder") == count
    run(clock, 59)
    assert alice.get(flag).json()["status"] == "open"
    run(clock, 1)
    seen = alice.get(flag)
    assert (seen.json()["status"], events(seen)) == ("escalated", ["raised", "escalated"])
    assert seen.json()["events"][-1]["actor_name"] == "System"
    assert kinds(signed_in("sam")) == ["escalated"]


def test_an_answer_stops_the_reminders(clock):
    alice, _, _, flag = flagged()
    alice.post(f"{flag}/acknowledge", json=ACK)
    run(clock, 1000)
    assert kinds(alice) == ["needs_response"]
    assert alice.get(flag).json()["status"] == "closed"


def test_silence_without_a_supervisor_fails_visibly(clock):
    alice, _, _, flag = flagged()
    run(clock, 240)
    assert alice.get(flag).json()["status"] == "escalation_failed"
    assert kinds(alice) == ["needs_response", "escalation_failed"]


def test_late_action_is_logged_but_only_the_supervisor_closes(clock):
    supervise()
    alice, _, note, flag = flagged()
    run(clock, 240)
    clock[0] += 1200
    late = alice.post(f"{flag}/acknowledge", json=ACK).json()
    assert (late["status"], late["events"][-1]["event"]) == ("escalated", "late_action")
    sam = signed_in("sam")
    item = f"{API}/escalations/{note['flag_id']}"
    assert sam.get(item).json()["events"][-1]["detail"] == ACK["action"]
    sam.post(f"{item}/decision", json={"decision": "close", "detail": "Synthetic."})
    assert alice.post(f"{flag}/acknowledge", json=ACK).status_code == 409


def test_reopening_starts_the_timer_again(clock):
    supervise()
    alice, _, note, flag = flagged()
    run(clock, 240)
    url = f"{API}/escalations/{note['flag_id']}/decision"
    signed_in("sam").post(url, json={"decision": "reopen", "detail": "Synthetic."})
    assert kinds(alice).count("needs_response") == 2
    run(clock, 60)
    assert alice.get(flag).json()["status"] == "open"
    assert kinds(alice)[-1] == "reminder"
    run(clock, 180)
    assert alice.get(flag).json()["status"] == "escalated"


def summaries(client):
    return [a["flag_ids"] for a in client.get(f"{API}/alerts").json() if a["kind"] == "daily_summary"]


def test_summary_at_default_end_of_day_and_late_ignores_wait(clock):
    supervise()
    alice, _, note, flag = flagged()
    alice.post(f"{flag}/ignore", json=IGNORE)
    clock[0] = at(1, "16:59:59")
    alerts.tick()
    assert summaries(alice) == []
    run(clock, 1)
    assert summaries(alice) == [[note["flag_id"]]]
    clock[0] = at(1, "18:00:00")
    second, _, other, second_flag = flagged()
    second.post(f"{second_flag}/ignore", json=IGNORE)
    run(clock, 3600)
    assert len(summaries(alice)) == 1
    clock[0] = at(2, "17:00:00")
    alerts.tick()
    assert summaries(alice) == [[other["flag_id"]], [note["flag_id"]]]
    assert summaries(signed_in("sam")) == []


def test_recorded_hours_are_used_and_missed_days_are_caught_up(clock):
    alice, _, note, flag = flagged()
    assert alice.get(f"{API}/working-hours").json() == {"end_time": "17:00"}
    for bad in ("24:00", "9:00", "12:60", ""):
        assert alice.put(f"{API}/working-hours", json={"end_time": bad}).status_code == 422
    assert alice.put(f"{API}/working-hours", json={"end_time": "12:30"}).status_code == 200
    alice.post(f"{flag}/ignore", json=IGNORE)
    clock[0] = at(1, "12:29:00")
    alerts.tick()
    assert summaries(alice) == []
    clock[0] = at(4, "09:00:00")  # The server was off for days.
    run(clock, 0)
    assert summaries(alice) == [[note["flag_id"]]]


def test_alerts_are_private_and_carry_no_patient_details(clock):
    alice, _, _, _ = flagged()
    assert TestClient(app).get(f"{API}/alerts").status_code == 401
    assert signed_in("bob").get(f"{API}/alerts").json() == []
    assert set(alice.get(f"{API}/alerts").json()[0]) == {"id", "kind", "flag_ids", "created_at"}
    evil = {"Origin": "https://evil.example"}
    body = {"end_time": "10:00"}
    assert alice.put(f"{API}/working-hours", json=body, headers=evil).status_code == 403


def test_a_failing_timer_does_not_stop_a_note_being_saved(monkeypatch):
    def broken(*args):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(alerts, "tick", broken)
    _, _, note, _ = flagged()
    assert note["flag_id"]


def test_the_server_runs_the_timer_by_itself(monkeypatch):
    runs = []
    monkeypatch.setattr(alerts, "tick", lambda: runs.append(1))
    monkeypatch.setattr(get_settings(), "scheduler_enabled", True)
    monkeypatch.setattr(get_settings(), "scheduler_interval_seconds", 0.01)
    with TestClient(app):
        deadline = time.time() + 2
        while len(runs) < 2 and time.time() < deadline:
            time.sleep(0.02)
    assert len(runs) >= 2


def sup_kinds(client):
    return [a["kind"] for a in reversed(client.get(f"{API}/alerts").json())]


def test_a_silent_supervisor_gets_reminders_then_the_flag_is_overdue(clock):
    supervise()
    alice, _, note, flag = flagged()
    alice.post(f"{flag}/ignore", json=IGNORE)
    sam = signed_in("sam")
    item = f"{API}/escalations/{note['flag_id']}"
    run(clock, 299)
    assert sup_kinds(sam).count("supervisor_reminder") == 0
    run(clock, 1)
    assert sup_kinds(sam).count("supervisor_reminder") == 1
    assert sam.get(item).json()["overdue"] is False
    run(clock, 1499)  # 1799 seconds in total.
    assert sam.get(item).json()["overdue"] is False
    assert "supervisor_overdue" not in sup_kinds(sam)
    run(clock, 1)
    assert sam.get(item).json()["overdue"] is True
    assert alice.get(flag).json()["overdue"] is True
    assert sup_kinds(sam).count("supervisor_overdue") == 1
    assert sup_kinds(alice).count("supervisor_overdue") == 1
    # One reminder per check (at 300, 1799 and 1800 seconds), never a backlog.
    assert sup_kinds(sam).count("supervisor_reminder") == 3
    run(clock, 600)
    assert sup_kinds(sam).count("supervisor_overdue") == 1  # Once only.
    assert alice.get(flag).json()["status"] == "escalated"  # Never closes by itself.


def test_after_a_long_outage_one_reminder_not_a_flood(clock):
    supervise()
    alice, _, _, flag = flagged()
    alice.post(f"{flag}/ignore", json=IGNORE)
    run(clock, 3 * 3600)
    assert signed_in("sam").get(f"{API}/alerts").json() and sup_kinds(signed_in("sam")).count("supervisor_reminder") == 1


def test_overdue_flags_come_first_for_the_supervisor(clock):
    supervise()
    alice, _, first, first_flag = flagged()
    alice.post(f"{first_flag}/ignore", json=IGNORE)
    run(clock, 1800)
    _, _, second, second_flag = flagged()
    alice.post(f"{second_flag}/ignore", json=IGNORE)
    listed = signed_in("sam").get(f"{API}/escalations").json()
    assert [f["overdue"] for f in listed] == [True, False]
    assert listed[0]["id"] == first["flag_id"]


def test_a_decision_stops_the_supervisor_reminders(clock):
    supervise()
    alice, _, note, flag = flagged()
    alice.post(f"{flag}/ignore", json=IGNORE)
    sam = signed_in("sam")
    run(clock, 600)
    sam.post(f"{API}/escalations/{note['flag_id']}/decision",
             json={"decision": "close", "detail": "Synthetic."})
    before = len(sam.get(f"{API}/alerts").json())
    run(clock, 5000)
    assert len(sam.get(f"{API}/alerts").json()) == before
