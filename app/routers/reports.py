from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.auth.dependencies import require_dispatcher
from app.dependencies.database import get_db
from app.models.fleet import Assignment, Responder, Vehicle
from app.models.incident import Incident
from app.schemas.incident import Priority, Status
from app.schemas.report import Dashboard, Report
from app.services.reports import build_report

router = APIRouter(tags=["Reports"], dependencies=[Depends(require_dispatcher)])

MAX_PERIOD = timedelta(days=367)


@router.get("/dashboard", response_model=Dashboard)
def get_dashboard(db: Session = Depends(get_db)):
    open_incidents = db.query(Incident).filter(
        Incident.status != Status.CLOSED.value
    )
    active_units = db.query(Assignment).filter(Assignment.cleared_at.is_(None))

    return Dashboard(
        open_incidents=open_incidents.count(),
        critical_incidents=open_incidents.filter(
            Incident.priority == Priority.CRITICAL.value
        ).count(),
        awaiting_dispatch=open_incidents.filter(
            Incident.status == Status.NEW.value
        ).count(),
        available_vehicles=db.query(Vehicle).filter(
            Vehicle.in_service,
            Vehicle.id.not_in(active_units.with_entities(Assignment.vehicle_id)),
        ).count(),
        active_units=active_units.count(),
        responders_on_duty=db.query(Responder).filter(Responder.on_duty).count(),
    )


@router.get("/reports", response_model=Report)
def get_report(
    start: AwareDatetime, end: AwareDatetime, db: Session = Depends(get_db)
):
    """Response times for incidents logged from start up to, not including, end."""

    if start >= end:
        raise HTTPException(
            status_code=422, detail="The start date must be before the end date"
        )

    if end - start > MAX_PERIOD:
        raise HTTPException(
            status_code=422, detail="Choose a period of one year or less"
        )

    return build_report(
        start.astimezone(timezone.utc), end.astimezone(timezone.utc), db
    )
