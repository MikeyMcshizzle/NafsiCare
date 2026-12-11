"""Findings and the differential for a patient. Only the patient's own clinician can use them."""

import logging
from datetime import date, datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from app import audit
from app.api.routes.auth import no_store, same_origin
from app.api.routes.patients import Clinician, Input, Limit, NoteId, Offset, PatientId, denied, owned_patient
from app.clinical import findings as store
from app.clinical import ledger
from app.engine import checklists
from app.engine.checklists import FRAMEWORKS, ChecklistError
from app.engine.evaluator import evaluate

router = APIRouter(prefix="/patients", tags=["findings"], dependencies=[Depends(no_store)])
Presence = Literal["present", "absent", "uncertain"]
Subject = Literal["client", "other"]
Timing = Literal["current", "past", "hypothetical"]


class FindingInput(Input):
    label: str = Field(..., min_length=1, max_length=60)
    presence: Presence
    subject: Subject = "client"
    timing: Timing = "current"
    period_start: date | None = None
    period_end: date | None = None
    quote: str = Field(..., min_length=1, max_length=500, description="Word for word from the note.")

    @model_validator(mode="after")
    def dates_in_order(self):
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("The end of the period cannot be before its start.")
        return self


class RejectInput(Input):
    reason: str = Field(..., min_length=3, max_length=300)


class Finding(BaseModel):
    id: int
    patient_id: int
    note_id: int
    session_date: date
    label: str
    presence: Presence
    subject: Subject
    timing: Timing
    period_start: date | None
    period_end: date | None
    quote: str
    source: Literal["clinician", "ai"]
    created_at: datetime
    rejected: bool
    reject_reason: str | None
    note_marked_wrong: bool


def as_finding(row) -> Finding:
    return Finding(
        id=row["id"], patient_id=row["patient_id"], note_id=row["note_id"],
        session_date=row["session_date"], label=row["label"], presence=row["presence"],
        subject=row["subject"], timing=row["timing"], period_start=row["period_start"],
        period_end=row["period_end"], quote=row["quote"], source=row["source"],
        created_at=datetime.fromtimestamp(row["created_at"], timezone.utc),
        rejected=bool(row["reject_reason"]), reject_reason=row["reject_reason"],
        note_marked_wrong=bool(row["note_marked"]),
    )


def lists():
    try:
        return checklists.load_all()
    except (ChecklistError, OSError) as error:
        raise HTTPException(503, "The checklists cannot be loaded. Ask the administrator to run check-checklists.") from error


@router.post("/{patient_id}/notes/{note_id}/findings", response_model=Finding, status_code=201,
             dependencies=[Depends(same_origin)])
def add_finding(patient_id: PatientId, note_id: NoteId, body: FindingInput, clinician: Clinician):
    if body.label not in checklists.vocabulary(lists()):
        raise HTTPException(422, "That label is not on any checklist.")
    try:
        row = store.create(
            clinician["id"], patient_id, note_id, body.label, body.presence, body.subject, body.timing,
            body.period_start.isoformat() if body.period_start else None,
            body.period_end.isoformat() if body.period_end else None, body.quote,
        )
    except store.NoteMarked:
        raise HTTPException(409, "This note is marked wrong, so no findings can be added to it.")
    except store.QuoteNotInNote:
        raise HTTPException(422, "The quote must appear word for word in the note.")
    if not row:
        denied(clinician, "note", note_id)
        raise HTTPException(404, "Note not found.")
    try:
        ledger.sync(clinician["id"], patient_id)  # Questions settled by this finding close themselves.
    except Exception:
        logging.getLogger(__name__).exception("Question sync failed after a finding was saved.")
    return as_finding(row)


@router.get("/{patient_id}/findings", response_model=list[Finding])
def list_findings(patient_id: PatientId, clinician: Clinician, limit: Limit = 100, offset: Offset = 0):
    owned_patient(clinician, patient_id)
    audit.log(clinician["id"], "findings_read", target_type="patient", target_id=patient_id, patient_id=patient_id)
    return [as_finding(r) for r in store.listing(clinician["id"], patient_id, limit, offset)]


@router.post("/{patient_id}/findings/{finding_id}/reject", response_model=Finding, status_code=201,
             dependencies=[Depends(same_origin)])
def reject_finding(patient_id: PatientId, finding_id: PatientId, body: RejectInput, clinician: Clinician):
    try:
        row = store.reject(clinician["id"], patient_id, finding_id, body.reason)
    except store.AlreadyRejected:
        raise HTTPException(409, "This finding is already rejected.")
    if not row:
        denied(clinician, "finding", finding_id)
        raise HTTPException(404, "Finding not found.")
    return as_finding(row)


@router.get("/{patient_id}/differential")
def differential(patient_id: PatientId, clinician: Clinician):
    """Every checklist, evaluated side by side. Fixed order: diagnosis name, then DSM before ICD.

    Nothing here is ranked or scored. A checklist that is a placeholder or not approved says so.
    """
    owned_patient(clinician, patient_id)
    found = lists()
    audit.log(clinician["id"], "differential_viewed", target_type="patient", target_id=patient_id, patient_id=patient_id)
    findings, basis = store.for_evaluation(clinician["id"], patient_id)
    order = {name: i for i, name in enumerate(FRAMEWORKS)}
    groups: dict[str, list] = {}
    for checklist in sorted(found, key=lambda c: (c["diagnosis"], order[c["framework"]])):
        groups.setdefault(checklist["diagnosis"], []).append(evaluate(checklist, findings))
    return {
        "patient_id": patient_id,
        "basis": basis,
        "diagnoses": [{"diagnosis": name, "results": results} for name, results in groups.items()],
        "reminder": "Support for the clinician's own judgement. Nothing here is a diagnosis.",
    }
