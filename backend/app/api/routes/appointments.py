"""A signed-in clinician's own diary. Someone else's patient or appointment looks like "not found"."""

from datetime import datetime, time, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator, model_validator

from app import audit
from app.api.routes.auth import current_user, no_store, same_origin
from app.api.routes.patients import Clinician, Input, PatientId, denied
from app.clinical import alerts, diary

router = APIRouter(prefix="/appointments", tags=["diary"], dependencies=[Depends(no_store)])

AppointmentId = PatientId
Kind = Literal["first", "follow_up"]
Aware = Annotated[datetime, Field(description="Must include a time zone, e.g. +03:00.")]
MAX_DAYS = 100


def needs_zone(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Include a time zone, for example +03:00.")
    return value


class AppointmentInput(Input):
    patient_id: int = Field(..., ge=1, le=2**62)
    starts_at: Aware
    minutes: int = Field(..., ge=5, le=480)
    kind: Kind = "follow_up"
    is_group: bool = False
    group_note: str | None = Field(None, max_length=300)
    repeat_weeks: int = Field(1, ge=1, le=26, description="Total number of weekly appointments.")

    _zone = field_validator("starts_at")(needs_zone)

    @model_validator(mode="after")
    def group_needs_a_note(self):
        note = (self.group_note or "").strip()
        if self.is_group and len(note) < 5:
            raise ValueError("A group session needs a short explanation (at least 5 characters).")
        if not self.is_group and note:
            raise ValueError("An explanation is only for group sessions.")
        self.group_note = note or None
        return self


class EventInput(Input):
    event: Literal["moved", "cancelled", "attended", "no_show"]
    starts_at: Aware | None = None
    reason: str | None = Field(None, max_length=300)

    _zone = field_validator("starts_at")(lambda v: v if v is None else needs_zone(v))

    @model_validator(mode="after")
    def move_needs_a_time(self):
        if self.event == "moved" and self.starts_at is None:
            raise ValueError("Say when to move it to.")
        if self.event != "moved" and self.starts_at is not None:
            raise ValueError("A new time is only for moving.")
        return self


class Appointment(BaseModel):
    id: int
    patient_id: int
    patient_name: str
    series_id: str | None
    kind: Kind
    is_group: bool
    group_note: str | None
    starts_at: datetime
    ends_at: datetime
    status: Literal["scheduled", "attended", "cancelled", "no_show"]
    last_reason: str | None
    after_hours: bool = False  # Ends after the finishing time the clinician recorded.


class HistoryItem(BaseModel):
    event: str
    starts_at: datetime
    ends_at: datetime
    reason: str | None
    actor_id: int
    at: datetime


def utc(at: float) -> datetime:
    return datetime.fromtimestamp(at, timezone.utc)


def as_appointment(row, finish: str) -> Appointment:
    end_local = datetime.fromtimestamp(row["ends_at"], diary.NAIROBI)
    hour, minute = map(int, finish.split(":"))
    limit = datetime.combine(end_local.date(), time(hour, minute), tzinfo=diary.NAIROBI)
    return Appointment(
        id=row["id"],
        patient_id=row["patient_id"],
        patient_name=row["patient_name"],
        series_id=row["series_id"],
        kind=row["kind"],
        is_group=bool(row["is_group"]),
        group_note=row["group_note"],
        starts_at=utc(row["starts_at"]),
        ends_at=utc(row["ends_at"]),
        status=diary.status_of(row),
        last_reason=row["last_reason"],
        after_hours=end_local > limit,
    )


def refuse(error: Exception):
    if isinstance(error, diary.Clash):
        who = "You have" if error.who == "clinician" else "This patient has"
        hint = " If it is a group session, mark it as one." if error.who == "clinician" else ""
        return HTTPException(409, f"{who} another appointment at {diary.local(error.at)}.{hint}")
    if isinstance(error, diary.OutOfRange):
        return HTTPException(422, "That date is more than 30 days back or a year ahead.")
    if isinstance(error, diary.ReasonNeeded):
        return HTTPException(422, "Correcting an earlier entry needs a short reason.")
    if isinstance(error, diary.BadChange):
        return HTTPException(409, str(error))
    raise error


@router.post("", response_model=list[Appointment], status_code=201, dependencies=[Depends(same_origin)])
def book(body: AppointmentInput, clinician: Clinician):
    try:
        rows = diary.create(
            clinician["id"], body.patient_id, body.starts_at.timestamp(), body.minutes,
            body.kind, body.is_group, body.group_note, body.repeat_weeks,
        )
    except (diary.Clash, diary.OutOfRange) as error:
        raise refuse(error)
    if rows is None:
        denied(clinician, "patient", body.patient_id)
        raise HTTPException(404, "Patient not found.")
    finish = alerts.end_time(clinician["id"])
    return [as_appointment(r, finish) for r in rows]


@router.get("", response_model=list[Appointment])
def list_appointments(
    clinician: Clinician,
    start: Aware,
    end: Aware,
    patient_id: Annotated[int | None, Query(ge=1, le=2**62)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
):
    try:
        needs_zone(start), needs_zone(end)
    except ValueError as error:
        raise HTTPException(422, str(error))
    if end <= start or end - start > timedelta(days=MAX_DAYS):
        raise HTTPException(422, f"Ask for at most {MAX_DAYS} days, with the end after the start.")
    audit.log(clinician["id"], "diary_viewed", patient_id=patient_id)
    finish = alerts.end_time(clinician["id"])
    rows = diary.listing(clinician["id"], start.timestamp(), end.timestamp(), patient_id, limit)
    return [as_appointment(r, finish) for r in rows]


@router.post("/{appointment_id}/events", response_model=Appointment, status_code=201, dependencies=[Depends(same_origin)])
def change(appointment_id: AppointmentId, body: EventInput, clinician: Clinician):
    try:
        row = diary.change(
            clinician["id"], appointment_id, body.event,
            body.starts_at.timestamp() if body.starts_at else None, body.reason,
        )
    except (diary.Clash, diary.OutOfRange, diary.BadChange, diary.ReasonNeeded) as error:
        raise refuse(error)
    if row is None:
        denied(clinician, "appointment", appointment_id)
        raise HTTPException(404, "Appointment not found.")
    return as_appointment(row, alerts.end_time(clinician["id"]))


@router.get("/{appointment_id}/history", response_model=list[HistoryItem])
def history(appointment_id: AppointmentId, clinician: Clinician):
    rows = diary.history(clinician["id"], appointment_id)
    if rows is None:
        denied(clinician, "appointment", appointment_id)
        raise HTTPException(404, "Appointment not found.")
    audit.log(clinician["id"], "diary_viewed", target_type="appointment", target_id=appointment_id)
    return [
        HistoryItem(
            event=r["event"], starts_at=utc(r["starts_at"]), ends_at=utc(r["ends_at"]),
            reason=r["reason"], actor_id=r["actor_id"], at=utc(r["created_at"]),
        )
        for r in rows
    ]
