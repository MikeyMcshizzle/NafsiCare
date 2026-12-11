"""The evaluator is pure: findings in, same answer out. All data here is invented."""

from app.engine.evaluator import evaluate

LIST = {
    "id": "t", "title": "t", "framework": "dsm", "diagnosis": "zztest", "version": "0", "placeholder": True,
    "sha256": "x", "approved_by": None, "min_met": 2, "duration_days": 10,
    "criteria": [
        {"id": "a", "label": "A", "finding_labels": ["zztest.a"], "essential": True},
        {"id": "b", "label": "B", "finding_labels": ["zztest.b"]},
        {"id": "c", "label": "C", "finding_labels": ["zztest.c"]},
    ],
    "rule_outs": ["r"],
}
_n = [0]


def f(label, presence="present", when="2026-12-01", subject="client", timing="current", rejected=False, **extra):
    _n[0] += 1
    return {"id": _n[0], "label": label, "presence": presence, "subject": subject, "timing": timing,
            "period_start": None, "period_end": None, "when": when, "rejected": rejected, **extra}


def status(result, cid):
    return next(c["status"] for c in result["criteria"] if c["id"] == cid)


def test_nothing_recorded_is_unknown_never_absent():
    r = evaluate(LIST, [])
    assert [c["status"] for c in r["criteria"]] == ["unknown"] * 3
    assert r["threshold"] == "undetermined" and not r["approved"]


def test_reached_needs_threshold_essentials_and_duration():
    r = evaluate(LIST, [f("zztest.a", when="2026-12-01"), f("zztest.b", when="2026-12-15")])
    assert r["coverage"]["met"] == 2 and r["duration"]["days"] == 14 and r["threshold"] == "reached"
    short = evaluate(LIST, [f("zztest.a", when="2026-12-01"), f("zztest.b", when="2026-12-03")])
    assert short["threshold"] == "undetermined" and {"kind": "duration", "criterion": None} in short["missing"]


def test_other_person_past_and_hypothetical_do_not_count():
    for kw in ({"subject": "other"}, {"timing": "past"}, {"timing": "hypothetical"}, {"rejected": True}):
        r = evaluate(LIST, [f("zztest.a", **kw)])
        assert status(r, "a") == "unknown" and r["findings_not_counted"] == 1


def test_absent_means_not_met_and_essential_absent_blocks():
    r = evaluate(LIST, [f("zztest.a", "absent"), f("zztest.b"), f("zztest.c")])
    assert status(r, "a") == "not_met" and r["threshold"] == "not_reached"


def test_uncertain_never_settles():
    r = evaluate(LIST, [f("zztest.b", "uncertain")])
    assert status(r, "b") == "unknown"


def test_latest_settled_finding_wins():
    r = evaluate(LIST, [f("zztest.b", "present", "2026-12-01"), f("zztest.b", "absent", "2026-12-08")])
    assert status(r, "b") == "not_met"
    r = evaluate(LIST, [f("zztest.b", "absent", "2026-12-01"), f("zztest.b", "present", "2026-12-08")])
    assert status(r, "b") == "met"


def test_same_date_present_and_absent_is_conflicting():
    r = evaluate(LIST, [f("zztest.b", "present"), f("zztest.b", "absent")])
    assert status(r, "b") == "conflicting" and {"kind": "conflict", "criterion": "b"} in r["missing"]


def test_same_input_same_output():
    data = [f("zztest.a"), f("zztest.b", when="2026-12-20")]
    assert evaluate(LIST, data) == evaluate(LIST, list(reversed(data)))


def test_uncounted_findings_are_still_listed_under_their_criterion():
    other = f("zztest.b", subject="other")
    past = f("zztest.b", timing="past")
    rejected = f("zztest.b", rejected=True)
    r = evaluate(LIST, [other, past, rejected])
    crit = next(c for c in r["criteria"] if c["id"] == "b")
    assert sorted(crit["finding_ids"]) == sorted([other["id"], past["id"], rejected["id"]])
    assert crit["status"] == "unknown" and r["findings_not_counted"] == 3
