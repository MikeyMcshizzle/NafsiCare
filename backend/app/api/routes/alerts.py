"""A signed-in clinician's own alerts and working hours."""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.routes.auth import no_store, same_origin
from app.api.routes.patients import Clinician, Input, Limit, Offset, Watcher
from app.clinical import alerts

router = APIRouter(tags=["alerts"], dependencies=[Depends(no_store)])


class Hours(Input):
    end_time: str = Field(..., pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")  # Nairobi time.


class Alert(BaseModel):
    id: int
    kind: str
    flag_ids: list[int]
    created_at: datetime


@router.get("/alerts", response_model=list[Alert])
def my_alerts(user: Watcher, limit: Limit = 50, offset: Offset = 0):
    return [
        Alert(
            id=row["id"],
            kind=row["kind"],
            flag_ids=json.loads(row["flag_ids"]),
            created_at=datetime.fromtimestamp(row["created_at"], timezone.utc),
        )
        for row in alerts.list_alerts(user["id"], limit, offset)
    ]


@router.get("/working-hours", response_model=Hours)
def my_hours(user: Watcher):
    return Hours(end_time=alerts.end_time(user["id"]))


@router.put("/working-hours", response_model=Hours, dependencies=[Depends(same_origin)])
def set_hours(body: Hours, user: Clinician):
    alerts.set_end_time(user["id"], body.end_time)
    return body
