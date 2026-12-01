import pytest
from test_flags import flagged
from test_patients import API, database, signed_in  # noqa: F401

from app.auth import store


@pytest.fixture
def clock(monkeypatch):
    current = [1_800_000_000.0]
    monkeypatch.setattr(store, "now", lambda: current[0])
    return current


POLLING = ("/flags", "/alerts", "/working-hours", "/escalations")


def test_polling_does_not_delay_the_idle_sign_out(clock):
    alice = signed_in("alice")
    for _ in range(3):  # Every 15 minutes: a screen left open on a timer.
        clock[0] += 15 * 60
        for path in POLLING:
            code = alice.get(API + path).status_code
            assert code == 200 or clock[0] >= 1_800_000_000 + 30 * 60
    assert alice.get(API + "/flags").status_code == 401  # 45 minutes without a person.


def test_real_requests_still_count_as_activity(clock):
    alice = signed_in("alice")
    clock[0] += 20 * 60
    assert alice.get(API + "/patients").status_code == 200  # A person using the app.
    clock[0] += 20 * 60
    assert alice.get(API + "/flags").status_code == 200


def test_polling_endpoints_need_a_session():
    from fastapi.testclient import TestClient

    from app.main import app

    for path in POLLING:
        assert TestClient(app).get(API + path).status_code == 401
