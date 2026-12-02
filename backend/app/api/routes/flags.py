"""Flag endpoints for the clinician who owns a flag and for their supervisor."""

import json
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import audit
from app.api.routes.auth import no_store, same_origin
from app.api.routes.patients import Clinician, Input, Limit, Offset, PatientId, Watcher
from app.clinical import alerts, flags

router = APIRouter(tags=["flags"], dependencies=[Depends(no_store)])

FlagId = PatientId
CONTEXT = 150  # Characters shown on each side of a matched term.
Reason = Literal["false_match", "historical_or_denied", "already_managed", "other"]


class Acknowledge(Input):
    action: str = Field(..., min_length=1, max_length=1000)


class Ignore(Input):
    reason: Reason
    detail: str = Field(..., min_length=1, max_length=500)


class Decision(Input):
    decision: Literal["close", "reopen"]
    detail: str = Field(..., min_length=1, max_length=1000)


class Event(BaseModel):
    event: str
    actor_name: str
    reason: Reason | None
    detail: str | None
    created_at: datetime


class Flag(BaseModel):
    id: int
    cause: Literal["matched", "failed"]  # "failed": the note was never screened.
    status: Literal["open", "closed", "escalated", "escalation_failed"]
    # Escalated, and the supervisor has not decided within the allowed time.
    overdue: bool = False
    patient_reference: str
    # Only on a clinician's own flags, so that they can open the note. Never for supervisors.
    patient_id: int | None = None
    note_id: int | None = None
    clinician_name: str
    list_approved: bool
    note_marked_wrong: bool
    passages: list[str]
    created_at: datetime
    events: list[Event]


def when(seconds: float) -> datetime:
    return datetime.fromtimestamp(seconds, timezone.utc)


def as_event(entry: dict) -> Event:
    # The timer records silence under the clinician's account; do not attribute it to them.
    silent = entry["event"].startswith("escalat") and entry["detail"] == alerts.SILENT
    actor = "System" if silent else entry["actor_name"]
    return Event(**{**entry, "actor_name": actor, "created_at": when(entry["created_at"])})


def as_flag(row: dict, own: bool = False) -> Flag:
    """Deliberately carries no patient name and not the whole note."""
    passages = [
        row[m["field"]][max(0, m["start"] - CONTEXT) : m["end"] + CONTEXT]
        for m in json.loads(row["matches"])
    ]
    return Flag(
        id=row["id"],
        cause=row["cause"],
        status=row["status"],
        overdue=row["status"] == "escalated"
        and alerts.now() - row["last_at"] >= alerts.SUPERVISOR_OVERDUE_AFTER,
        patient_reference=f"P-{row['patient_id']:06d}",
        patient_id=row["patient_id"] if own else None,
        note_id=row["note_id"] if own else None,
        clinician_name=row["clinician_name"],
        list_approved=bool(row["list_approved"]),
        note_marked_wrong=row["mark_reason"] is not None,
        passages=list(dict.fromkeys(passages)),
        created_at=when(row["created_at"]),
        events=[as_event(e) for e in row["events"]],
    )


def found(row: dict | None, own: bool = False) -> Flag:
    if not row:
        raise HTTPException(status_code=404, detail="Flag not found.")
    return as_flag(row, own)


def deny(user_id: int, flag_id: int) -> None:
    key = f"denied:{user_id}:flag:{flag_id}"
    audit.log(user_id, "access_denied", target_type="flag", target_id=flag_id, once_key=key)


def seen_by_supervisor(user_id: int, row: dict) -> None:
    """Once per escalation, so refreshing the page does not fill the log."""
    key = f"seen:{row['id']}:{row['last_at']}:{user_id}"
    audit.log(user_id, "flag_seen_by_supervisor", target_type="flag", target_id=row["id"],
              patient_id=row["patient_id"], once_key=key)


def respond(action, *args) -> Flag:
    try:
        row = action(*args)
        if row is None:
            deny(args[0], args[1])
        return found(row, own=True)
    except flags.WrongState:
        raise HTTPException(status_code=409, detail="This flag is not waiting for you.")
    except flags.Reopened:
        raise HTTPException(
            status_code=409,
            detail="A supervisor reopened this flag, so it cannot be ignored again. "
            "Acknowledge it and record what you did.",
        )
    except flags.WrongReason:
        raise HTTPException(
            status_code=422, detail="Nothing was matched, so this cannot be a false match."
        )


@router.get("/flags", response_model=list[Flag])
def my_flags(user: Watcher, limit: Limit = 50, offset: Offset = 0):
    return [as_flag(r, own=True) for r in flags.list_flags(user["id"], False, limit, offset)]


@router.get("/flags/{flag_id}", response_model=Flag)
def my_flag(flag_id: FlagId, user: Watcher):
    return found(flags.get_flag(user["id"], flag_id, False), own=True)


@router.post("/flags/{flag_id}/acknowledge", response_model=Flag,
             dependencies=[Depends(same_origin)])
def acknowledge(flag_id: FlagId, body: Acknowledge, user: Clinician):
    return respond(flags.acknowledge, user["id"], flag_id, body.action)


@router.post("/flags/{flag_id}/ignore", response_model=Flag,
             dependencies=[Depends(same_origin)])
def ignore(flag_id: FlagId, body: Ignore, user: Clinician):
    flag = respond(flags.ignore, user["id"], flag_id, body.reason, body.detail)
    alerts.safe_tick()  # Alert the supervisor at once.
    return flag


@router.get("/escalations", response_model=list[Flag])
def escalations(user: Watcher, limit: Limit = 50, offset: Offset = 0):
    listed = flags.list_flags(user["id"], True, limit, offset)
    for row in listed:
        seen_by_supervisor(user["id"], row)
    rows = [as_flag(r) for r in listed]
    return sorted(rows, key=lambda flag: not flag.overdue)  # Overdue first, stable otherwise.


@router.get("/escalations/{flag_id}", response_model=Flag)
def escalation(flag_id: FlagId, user: Watcher):
    row = flags.get_flag(user["id"], flag_id, True)
    if row:
        seen_by_supervisor(user["id"], row)
    else:
        deny(user["id"], flag_id)
    return found(row)


@router.post("/escalations/{flag_id}/decision", response_model=Flag,
             dependencies=[Depends(same_origin)])
def decision(flag_id: FlagId, body: Decision, user: Clinician):
    row = flags.decide(user["id"], flag_id, body.decision == "close", body.detail)
    if row is None:
        deny(user["id"], flag_id)
    flag = found(row)
    alerts.safe_tick()  # A reopened flag needs the clinician again.
    return flag
