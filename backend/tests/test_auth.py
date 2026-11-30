from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.auth import store
from app.core.config import get_settings
from app.main import app

EMAIL = "test.clinician@example.com"
PASSWORD = "synthetic-passphrase-1"
BASE = "/api/v1/auth"


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "database_path", str(tmp_path / "test.db"))
    store.init_db()
    store.create_user(EMAIL, "Test Clinician", PASSWORD)


@pytest.fixture
def clock(monkeypatch):
    time = {"now": 1_000_000.0}
    monkeypatch.setattr(store, "now", lambda: time["now"])
    return time


def sign_in(client, password=PASSWORD, email=EMAIL, **kwargs):
    return client.post(f"{BASE}/login", json={"email": email, "password": password}, **kwargs)


def test_signed_out_requests_are_rejected():
    client = TestClient(app)
    assert client.get(f"{BASE}/me").status_code == 401
    assert client.post(f"{BASE}/activity").status_code == 401
    client.cookies.set("nafsi_session", "made-up-token")
    assert client.get(f"{BASE}/me").status_code == 401


def test_sign_in_sets_protected_cookie_and_sign_out_revokes_it():
    client = TestClient(app)
    response = sign_in(client, email="  TEST.Clinician@Example.com ")
    assert response.status_code == 200
    assert "password" not in response.text
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert response.headers["cache-control"] == "no-store"
    token = client.cookies["nafsi_session"]
    assert client.get(f"{BASE}/me").json()["email"] == EMAIL

    assert client.post(f"{BASE}/logout").status_code == 204
    replay = TestClient(app)
    replay.cookies.set("nafsi_session", token)
    assert replay.get(f"{BASE}/me").status_code == 401


def test_cookie_is_https_only_outside_development(monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert "secure" in sign_in(TestClient(app)).headers["set-cookie"].lower()


def test_wrong_password_and_unknown_email_look_the_same():
    client = TestClient(app)
    wrong = sign_in(client, "not-the-password")
    unknown = sign_in(client, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert "nafsi_session" not in client.cookies


def test_database_holds_no_plain_password_or_session_token():
    client = TestClient(app)
    sign_in(client)
    with open(get_settings().database_path, "rb") as file:
        raw = file.read()
    assert PASSWORD.encode() not in raw
    assert client.cookies["nafsi_session"].encode() not in raw


def test_idle_session_expires_and_checking_it_does_not_extend_it(clock):
    client = TestClient(app)
    sign_in(client)
    clock["now"] += 29 * 60
    assert client.get(f"{BASE}/me").status_code == 200
    clock["now"] += 2 * 60
    assert client.get(f"{BASE}/me").status_code == 401


def test_activity_extends_idle_time_but_not_the_maximum(clock):
    client = TestClient(app)
    sign_in(client)
    for _ in range(35):  # Active every 20 minutes for under 12 hours.
        clock["now"] += 20 * 60
        assert client.post(f"{BASE}/activity").status_code == 204
    clock["now"] += 21 * 60
    assert client.get(f"{BASE}/me").status_code == 401


def test_lockout_is_temporary_and_tied_to_email_and_address(clock):
    attacker = TestClient(app, client=("10.0.0.1", 1000))
    for _ in range(5):
        assert sign_in(attacker, "wrong").status_code == 401
    blocked = sign_in(attacker)  # Even the right password waits.
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) <= 900

    owner = TestClient(app, client=("10.0.0.2", 1000))
    assert sign_in(owner).status_code == 200

    clock["now"] += 15 * 60 + 1
    assert sign_in(attacker).status_code == 200


def test_parallel_guesses_cannot_exceed_the_limit():
    with ThreadPoolExecutor(max_workers=12) as pool:
        waits = list(pool.map(lambda _: store.reserve_attempt(EMAIL, "10.0.0.9"), range(20)))
    assert waits.count(0) == 5


def test_other_websites_cannot_sign_in_or_out():
    client = TestClient(app)
    evil = {"Origin": "https://evil.example"}
    assert sign_in(client, headers=evil).status_code == 403
    assert sign_in(client, headers={"Origin": "http://testserver"}).status_code == 200
    assert client.post(f"{BASE}/logout", headers=evil).status_code == 403
    assert client.get(f"{BASE}/me").status_code == 200


def test_disabling_or_resetting_ends_sessions():
    client = TestClient(app)
    sign_in(client)
    store.set_active(EMAIL, False)
    assert client.get(f"{BASE}/me").status_code == 401
    assert sign_in(client).status_code == 401

    store.set_active(EMAIL, True)
    sign_in(client)
    store.reset_password(EMAIL, "another-passphrase-2")
    assert client.get(f"{BASE}/me").status_code == 401
    assert sign_in(client).status_code == 401
    assert sign_in(client, "another-passphrase-2").status_code == 200


def test_account_rules():
    with pytest.raises(ValueError):
        store.create_user("short@example.com", "Short", "tooshort")
    with pytest.raises(ValueError):
        store.create_user(EMAIL.upper(), "Duplicate", PASSWORD)


def test_forged_forwarding_headers_do_not_reset_the_limit():
    codes = [
        sign_in(
            TestClient(app, client=(f"10.1.0.{i}", 1000)),
            "wrong",
            headers={"X-Forwarded-For": f"10.1.0.{i}"},
        ).status_code
        for i in range(7)
    ]
    assert codes == [401] * 5 + [429] * 2


def test_lockout_lasts_fifteen_minutes_from_the_fifth_attempt(clock):
    client = TestClient(app)
    sign_in(client, "wrong")
    clock["now"] += 899
    for _ in range(4):
        sign_in(client, "wrong")
    clock["now"] += 2
    assert sign_in(client).status_code == 429
    clock["now"] += 899
    assert sign_in(client).status_code == 200


def test_unknown_host_is_refused():
    client = TestClient(app, base_url="http://evil.example")
    assert sign_in(client).status_code == 400


def test_invalid_input_never_echoes_the_password():
    client = TestClient(app)
    missing = client.post(f"{BASE}/login", json={"password": PASSWORD})
    assert missing.status_code == 422
    assert PASSWORD not in missing.text
    assert missing.headers["cache-control"] == "no-store"
    surrogate = client.post(
        f"{BASE}/login",
        content=b'{"email": "a@\\ud800.com", "password": "x"}',
        headers={"Content-Type": "application/json"},
    )
    assert surrogate.status_code == 422
