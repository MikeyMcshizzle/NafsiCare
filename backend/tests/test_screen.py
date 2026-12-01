import hashlib
import json

import pytest
from test_patients import API, add_patient, database, signed_in  # noqa: F401

from app.core.config import get_settings
from app.safety.screen import screen

HEADER = "language,category,term\n"


def found(text):
    return screen({"content": text})["status"]


def use_list(tmp_path, monkeypatch, body):
    path = tmp_path / "terms.csv"
    path.write_text(body, encoding="utf-8")
    monkeypatch.setattr(get_settings(), "risk_terms_path", str(path))
    return path


@pytest.mark.parametrize(
    "text",
    [
        "zztest suicide",
        "Said: ZZTEST, Suicide.",
        "zztest\nsuicide",
        "zztest-suicide",
        "Denies zztest suicide",
        "zz­test súicide",
        "zztest kujiua leo",
        "ni zztest sheng self harm",
    ],
)
def test_listed_terms_are_found(text):
    assert found(text) == "matched"


@pytest.mark.parametrize("text", ["zztest", "zztest suicides", "suicide zztest", "Synthetic."])
def test_only_whole_listed_phrases_match(text):
    assert found(text) == "no_match"


def test_match_points_at_the_original_words():
    text = "Leo: ZZTest,  Suicide!"
    match = screen({"content": text})["matches"][0]
    assert text[match["start"] : match["end"]] == match["excerpt"] == "ZZTest,  Suicide"


@pytest.mark.parametrize(
    "body",
    [
        "",
        HEADER,
        "term\nx\n",
        HEADER + "en,suicide\n",
        HEADER + "en,suicide,one,two\n",
        HEADER + "fr,suicide,x\n",
        HEADER + "en,other,x\n",
        HEADER + "en,suicide,...\n",
    ],
)
def test_a_bad_list_fails_instead_of_reporting_no_match(tmp_path, monkeypatch, body):
    use_list(tmp_path, monkeypatch, body)
    assert found("zztest suicide") == "failed"


def test_note_is_saved_and_marked_failed_when_the_list_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "risk_terms_path", str(tmp_path / "missing.csv"))
    alice = signed_in("alice")
    url = f"{API}/patients/{add_patient(alice)}/notes"
    saved = alice.post(url, json={"session_date": "2026-12-01", "content": "Synthetic."})
    assert saved.status_code == 201
    assert saved.json()["screening"]["status"] == "failed"
    assert saved.json()["screening"]["urgent"] is True
    flag = f"{API}/flags/{saved.json()['flag_id']}"
    seen = alice.get(flag).json()
    assert (seen["cause"], seen["status"], seen["passages"]) == ("failed", "open", [])
    false_match = {"reason": "false_match", "detail": "Synthetic."}
    assert alice.post(f"{flag}/ignore", json=false_match).status_code == 422
    ignored = alice.post(f"{flag}/ignore", json={**false_match, "reason": "other"})
    assert ignored.json()["status"] == "escalation_failed"
    assert alice.get(url).json()[0]["screening"]["status"] == "failed"


def test_saving_a_note_returns_and_keeps_the_urgent_result():
    alice = signed_in("alice")
    url = f"{API}/patients/{add_patient(alice)}/notes"
    body = {"session_date": "2026-12-01", "title": "zztest self harm", "content": "Synthetic."}
    saved = alice.post(url, json=body).json()
    assert saved["screening"]["urgent"] is True
    assert saved["screening"]["list_approved"] is False
    assert saved["screening"]["matches"][0]["field"] == "title"
    assert alice.get(url).json() == [saved]


def test_approval_is_lost_when_the_list_changes(tmp_path, monkeypatch):
    path = use_list(tmp_path, monkeypatch, HEADER + "en,suicide,zztest suicide\n")
    assert screen({"content": "x"})["list_approved"] is False
    approval = {
        "approved_by": "Synthetic Reviewer",
        "approved_on": "2026-12-01",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    path.with_suffix(".approval.json").write_text(json.dumps(approval), encoding="utf-8")
    assert screen({"content": "x"})["list_approved"] is True
    path.write_text(HEADER + "en,suicide,changed\n", encoding="utf-8")
    assert screen({"content": "x"})["list_approved"] is False
