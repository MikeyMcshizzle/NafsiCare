"""Check a patient's findings against one checklist. Plain rules, no AI, no scores.

The same findings always give the same answer. Only findings that are active (not rejected),
about the client, and describing the present count. Each criterion is:
  met          the latest settled finding (present or absent) says present
  not_met      the latest settled finding says absent
  conflicting  present and absent findings share the latest date, so nothing settles it
  unknown      nothing settled yet ("uncertain" findings never settle anything)
"Unknown" means no evidence recorded, never "looked and found nothing".
"""

from datetime import date


def counts(finding: dict) -> bool:
    return not finding["rejected"] and finding["subject"] == "client" and finding["timing"] == "current"


def _criterion(criterion: dict, findings: list[dict]) -> dict:
    mine = [f for f in findings if f["label"] in criterion["finding_labels"]]
    settled = [f for f in mine if f["presence"] in ("present", "absent")]
    result = {"id": criterion["id"], "label": criterion["label"], "essential": criterion.get("essential", False),
              "finding_labels": criterion["finding_labels"], "finding_ids": [f["id"] for f in mine]}
    if not settled:
        return {**result, "status": "unknown", "reason": "No present or absent finding is recorded."}
    latest = max(f["when"] for f in settled)
    kinds = {f["presence"] for f in settled if f["when"] == latest}
    if kinds == {"present", "absent"}:
        return {**result, "status": "conflicting", "reason": f"Present and absent findings share {latest}."}
    status = "met" if kinds == {"present"} else "not_met"
    return {**result, "status": status, "reason": f"Latest settled finding is {kinds.copy().pop()}, dated {latest}."}


def _duration(checklist: dict, met: list[dict], findings: list[dict]) -> dict:
    needed = checklist.get("duration_days")
    if not needed:
        return {"needed_days": None, "status": "not_required", "days": None}
    ids = {i for c in met for i in c["finding_ids"]}
    support = [f for f in findings if f["id"] in ids and f["presence"] == "present"]
    if not support:
        return {"needed_days": needed, "status": "unknown", "days": None}
    start = min(date.fromisoformat(f["period_start"] or f["when"]) for f in support)
    end = max(date.fromisoformat(f["period_end"] or f["when"]) for f in support)
    days = (end - start).days
    return {"needed_days": needed, "status": "met" if days >= needed else "short", "days": days,
            "from": start.isoformat(), "to": end.isoformat()}


def evaluate(checklist: dict, findings: list[dict]) -> dict:
    used = [f for f in findings if counts(f)]
    criteria = [_criterion(c, used) for c in checklist["criteria"]]
    tally = {s: sum(c["status"] == s for c in criteria) for s in ("met", "not_met", "unknown", "conflicting")}
    duration = _duration(checklist, [c for c in criteria if c["status"] == "met"], used)
    need = checklist["min_met"]
    missing = [{"kind": "unknown", "criterion": c["id"]} for c in criteria if c["status"] == "unknown"]
    missing += [{"kind": "conflict", "criterion": c["id"]} for c in criteria if c["status"] == "conflicting"]
    essential_bad = [c for c in criteria if c["essential"] and c["status"] == "not_met"]
    essential_open = [c for c in criteria if c["essential"] and c["status"] != "met"]
    if essential_bad or tally["met"] + tally["unknown"] + tally["conflicting"] < need:
        threshold = "not_reached"
    elif tally["met"] >= need and not essential_open and duration["status"] in ("met", "not_required"):
        threshold = "reached"
    else:
        threshold = "undetermined"
        if tally["met"] >= need and not essential_open and duration["status"] != "met":
            missing.append({"kind": "duration", "criterion": None})
        missing += [{"kind": "essential", "criterion": c["id"]} for c in essential_open
                    if c["status"] not in ("unknown", "conflicting")]
    # Show every finding about a criterion, even those that do not count, so none can go missing.
    for c, source in zip(criteria, checklist["criteria"]):
        c["finding_ids"] = [f["id"] for f in findings if f["label"] in source["finding_labels"]]
    return {
        "checklist": {k: checklist[k] for k in ("id", "title", "framework", "diagnosis", "version",
                                                 "placeholder", "sha256", "approved_by")},
        "approved": bool(checklist["approved_by"]) and not checklist["placeholder"],
        "criteria": criteria, "coverage": {**tally, "total": len(criteria), "needed": need},
        "duration": duration, "threshold": threshold, "missing": missing,
        "rule_outs": checklist.get("rule_outs", []),
        "findings_counted": len(used), "findings_not_counted": len(findings) - len(used),
    }
