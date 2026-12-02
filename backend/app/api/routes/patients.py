"""Patient and session note endpoints. All require a signed-in clinician."""

import json
from datetime import date, datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app import audit
from app.api.routes.auth import current_user, no_store, same_origin, watching_user
from app.clinical import alerts, store
from app.safety.screen import screen

router = APIRouter(prefix="/patients", tags=["patients"], dependencies=[Depends(no_store)])

Clinician = Annotated[object, Depends(current_user)]
Watcher = Annotated[object, Depends(watching_user)]
PatientId = Annotated[int, Path(ge=1, le=2**62)]
NoteId = PatientId
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=1_000_000)]


class Input(BaseModel):
    # Unknown fields, such as an owner id, are rejected.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("*")
    @classmethod
    def must_be_text(cls, value):
        if isinstance(value, str):
            value.encode("utf-8")  # Raises ValueError for unpaired surrogates.
        return value


class PatientInput(Input):
    full_name: str = Field(..., min_length=1, max_length=200)
    date_of_birth: date | None = None


class NoteInput(Input):
    session_date: date
    title: str = Field("Session note", min_length=1, max_length=200)
    content: str = Field(..., min_length=1, max_length=20_000)


MarkReason = Literal["wrong_patient", "wrong_content", "duplicate"]


class MarkInput(Input):
    reason: MarkReason
    explanation: str = Field(..., min_length=1, max_length=500)


class Patient(BaseModel):
    id: int
    full_name: str
    date_of_birth: date | None
    created_at: datetime


class Mark(BaseModel):
    reason: MarkReason
    explanation: str
    author_id: int
    created_at: datetime


class Match(BaseModel):
    field: Literal["title", "content"]
    start: int
    end: int
    excerpt: str
    term: str
    language: str
    category: str


class Screening(BaseModel):
    """Whether a listed term was found. "no_match" does not mean the person is safe."""

    status: Literal["matched", "no_match", "failed", "not_screened"] = "not_screened"
    urgent: bool = False
    list_approved: bool = False
    matches: list[Match] = []


class Note(BaseModel):
    id: int
    patient_id: int
    author_id: int
    session_date: date
    title: str
    content: str
    created_at: datetime
    mark: Mark | None = None  # Set when the author has marked the note as wrong.
    screening: Screening = Screening()
    flag_id: int | None = None


def as_model(model, row):
    data = dict(row)
    data["created_at"] = datetime.fromtimestamp(data["created_at"], timezone.utc)
    return model(**{name: data[name] for name in model.model_fields if name in data})


def as_note(row) -> Note:
    note = as_model(Note, row)
    data = dict(row)
    if data.get("screen_status"):
        note.screening = Screening(
            status=data["screen_status"],
            urgent=data["screen_status"] in ("matched", "failed"),
            list_approved=bool(data["screen_list_approved"]),
            matches=json.loads(data["screen_matches"]),
        )
    if data.get("mark_reason"):
        note.mark = Mark(
            reason=data["mark_reason"],
            explanation=data["mark_explanation"],
            author_id=data["mark_author_id"],
            created_at=datetime.fromtimestamp(data["mark_created_at"], timezone.utc),
        )
    return note


def denied(clinician, target_type: str, target_id: int) -> None:
    """Record an attempt on a record that is not theirs, once per person and record."""
    key = f"denied:{clinician['id']}:{target_type}:{target_id}"
    audit.log(clinician["id"], "access_denied", target_type=target_type, target_id=target_id, once_key=key)


def owned_patient(clinician, patient_id: int):
    """Same answer for "does not exist" and "belongs to someone else"."""
    row = store.get_patient(clinician["id"], patient_id)
    if not row:
        denied(clinician, "patient", patient_id)
        raise HTTPException(status_code=404, detail="Patient not found.")
    return row


@router.post("", response_model=Patient, status_code=201, dependencies=[Depends(same_origin)])
def create_patient(body: PatientInput, clinician: Clinician):
    born = body.date_of_birth.isoformat() if body.date_of_birth else None
    return as_model(Patient, store.create_patient(clinician["id"], body.full_name, born))


@router.get("", response_model=list[Patient])
def list_patients(clinician: Clinician, limit: Limit = 50, offset: Offset = 0):
    audit.log(clinician["id"], "patients_listed")
    return [as_model(Patient, r) for r in store.list_patients(clinician["id"], limit, offset)]


@router.get("/{patient_id}", response_model=Patient)
def get_patient(patient_id: PatientId, clinician: Clinician):
    row = owned_patient(clinician, patient_id)
    audit.log(clinician["id"], "patient_opened", target_type="patient", target_id=patient_id, patient_id=patient_id)
    return as_model(Patient, row)


@router.post(
    "/{patient_id}/notes",
    response_model=Note,
    status_code=201,
    dependencies=[Depends(same_origin)],
)
def create_note(patient_id: PatientId, body: NoteInput, clinician: Clinician):
    row = store.create_note(
        clinician["id"],
        patient_id,
        body.session_date.isoformat(),
        body.title,
        body.content,
        screen({"title": body.title, "content": body.content}),
    )
    if not row:
        denied(clinician, "patient", patient_id)
        raise HTTPException(status_code=404, detail="Patient not found.")
    if row["flag_id"]:
        alerts.safe_tick()  # Alert at once rather than at the next timer run.
    return as_note(row)


@router.get("/{patient_id}/notes", response_model=list[Note])
def list_notes(patient_id: PatientId, clinician: Clinician, limit: Limit = 50, offset: Offset = 0):
    owned_patient(clinician, patient_id)
    audit.log(clinician["id"], "notes_read", target_type="patient", target_id=patient_id, patient_id=patient_id)
    rows = store.list_notes(clinician["id"], patient_id, limit, offset)
    return [as_note(r) for r in rows]


@router.post(
    "/{patient_id}/notes/{note_id}/mark",
    response_model=Note,
    status_code=201,
    dependencies=[Depends(same_origin)],
)
def mark_note(patient_id: PatientId, note_id: NoteId, body: MarkInput, clinician: Clinician):
    """The note itself is never changed, and a mark cannot be undone."""
    try:
        row = store.mark_note(
            clinician["id"], patient_id, note_id, body.reason, body.explanation
        )
    except store.NotAuthor:
        raise HTTPException(status_code=403, detail="Only the note's author can mark it.")
    except store.AlreadyMarked:
        raise HTTPException(status_code=409, detail="This note is already marked.")
    if not row:
        denied(clinician, "note", note_id)
        raise HTTPException(status_code=404, detail="Note not found.")
    return as_note(row)
