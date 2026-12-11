"""Open questions for a patient and the capped list for the next session. Only their own clinician."""

import logging
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app import audit
from app.api.routes.auth import no_store, same_origin
from app.api.routes.patients import Clinician, Input, Limit, NoteId, Offset, PatientId, denied, owned_patient
from app.clinical import ledger
from app.engine.checklists import ChecklistError
from app.engine.questions import CATEGORIES

router = APIRouter(prefix="/patients", tags=["questions"], dependencies=[Depends(no_store)])
QuestionId = PatientId
Event = Literal["asked", "answered", "parked", "resumed", "not_relevant", "dropped"]
DEFAULT_LIST, MAX_LIST = 6, 7


class RaiseInput(Input):
    bank_id: str = Field(..., min_length=1, max_length=60)


class ChangeInput(Input):
    event: Event
    reason: str | None = Field(None, min_length=3, max_length=300)
    revisit_on: date | None = None
    note_id: int | None = Field(None, ge=1, le=2**62)


class Question(BaseModel):
    id: int
    patient_id: int
    bank_id: str
    text: str
    category: Literal["safety", "diagnostic", "reflection"]
    why: str
    state: str
    reason: str | None
    revisit_on: date | None
    age_days: int
    source: Literal["system", "clinician", "ai"]
    approved: bool
    placeholder: bool
    created_at: datetime


def as_question(row) -> Question:
    created = datetime.fromtimestamp(row["created_at"], timezone.utc)
    link = " / ".join(x for x in (row["checklist_id"], row["criterion_id"]) if x)
    return Question(
        id=row["id"], patient_id=row["patient_id"], bank_id=row["bank_id"], text=row["text"],
        category=row["category"], why=row["trigger_kind"] + (f" ({link})" if link else ""),
        state=row["state"], reason=row["reason"], revisit_on=row["revisit_on"],
        age_days=max(0, int((ledger.now() - row["created_at"]) // 86400)), source=row["source"],
        approved=bool(row["approved_by"]) and not row["placeholder"], placeholder=bool(row["placeholder"]),
        created_at=created,
    )


def run_sync(clinician_id: int, patient_id: int) -> dict:
    try:
        return ledger.sync(clinician_id, patient_id)
    except (ChecklistError, OSError) as error:
        raise HTTPException(503, "The question bank cannot be loaded. Ask the administrator to run check-questions.") from error


@router.post("/{patient_id}/questions/refresh", dependencies=[Depends(same_origin)])
def refresh(patient_id: PatientId, clinician: Clinician):
    owned_patient(clinician, patient_id)
    return run_sync(clinician["id"], patient_id)


@router.post("/{patient_id}/questions", response_model=Question, status_code=201, dependencies=[Depends(same_origin)])
def raise_one(patient_id: PatientId, body: RaiseInput, clinician: Clinician):
    try:
        row = ledger.raise_from_bank(clinician["id"], patient_id, body.bank_id)
    except ledger.UnknownQuestion:
        raise HTTPException(422, "That question is not in the question bank.")
    except (ChecklistError, OSError) as error:
        raise HTTPException(503, "The question bank cannot be loaded. Ask the administrator to run check-questions.") from error
    if not row:
        denied(clinician, "patient", patient_id)
        raise HTTPException(404, "Patient not found.")
    return as_question(row)


@router.get("/{patient_id}/questions", response_model=list[Question])
def list_questions(patient_id: PatientId, clinician: Clinician, open_only: bool = True,
                   limit: Limit = 100, offset: Offset = 0):
    owned_patient(clinician, patient_id)
    audit.log(clinician["id"], "questions_read", target_type="patient", target_id=patient_id, patient_id=patient_id)
    return [as_question(r) for r in ledger.listing(clinician["id"], patient_id, open_only, limit, offset)]


@router.post("/{patient_id}/questions/{question_id}/events", response_model=Question, status_code=201,
             dependencies=[Depends(same_origin)])
def change_question(patient_id: PatientId, question_id: QuestionId, body: ChangeInput, clinician: Clinician):
    if body.revisit_on and body.event != "parked":
        raise HTTPException(422, "A revisit date only goes with parking a question.")
    if body.note_id and body.event != "answered":
        raise HTTPException(422, "A note can only be linked when a question is answered.")
    try:
        row = ledger.change(clinician["id"], patient_id, question_id, body.event, body.reason,
                            body.revisit_on.isoformat() if body.revisit_on else None, body.note_id)
    except ledger.BadMove as error:
        raise HTTPException(409, str(error))
    except ledger.ReasonNeeded:
        raise HTTPException(422, "Say why (at least 3 characters).")
    except ledger.BadNote:
        raise HTTPException(422, "That note is not one of this patient's usable notes.")
    if not row:
        denied(clinician, "question", question_id)
        raise HTTPException(404, "Question not found.")
    return as_question(row)


@router.get("/{patient_id}/questions/{question_id}/history")
def question_history(patient_id: PatientId, question_id: QuestionId, clinician: Clinician):
    rows = ledger.history(clinician["id"], patient_id, question_id)
    if rows is None:
        denied(clinician, "question", question_id)
        raise HTTPException(404, "Question not found.")
    return [{**{k: r[k] for k in ("id", "event", "reason", "revisit_on", "note_id", "actor_id")},
             "at": datetime.fromtimestamp(r["created_at"], timezone.utc)} for r in rows]


@router.get("/{patient_id}/next-session")
def next_session(patient_id: PatientId, clinician: Clinician, limit: int = Query(DEFAULT_LIST, ge=1, le=MAX_LIST)):
    """A short list: safety first, then diagnostic gaps, then reflection. Older first within each.

    Parked questions stay out of it until their revisit date. Everything else stays in the ledger.
    """
    owned_patient(clinician, patient_id)
    audit.log(clinician["id"], "questions_read", target_type="patient", target_id=patient_id, patient_id=patient_id)
    today = ledger.today()
    rows = ledger.listing(clinician["id"], patient_id, True, 2000, 0)
    due = [r for r in rows if r["state"] != "parked" or (r["revisit_on"] and date.fromisoformat(r["revisit_on"]) <= today)]
    due.sort(key=lambda r: (CATEGORIES.index(r["category"]), r["created_at"], r["id"]))
    return {
        "patient_id": patient_id,
        "items": [as_question(r) for r in due[:limit]],
        "held_back": max(0, len(due) - limit),
        "parked": sum(r["state"] == "parked" for r in rows) - sum(r["state"] == "parked" for r in due),
        "reminder": "Questions for the clinician to consider. Nothing here is a finding.",
    }
