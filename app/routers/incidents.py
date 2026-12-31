from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth.dependencies import require_dispatcher
from app.dependencies.database import get_db
from app.models.incident import Incident
from app.schemas.incident import (
    IncidentCreate,
    IncidentResponse,
    IncidentUpdate,
    Status,
)
from app.services.dispatch import change_incident_status, lock_incident
from app.services.live import announce_changes

router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"],
    dependencies=[Depends(require_dispatcher), Depends(announce_changes)],
)


def find_incident(incident_id: int, db: Session) -> Incident:
    incident = db.get(Incident, incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return incident


@router.put("/{incident_id}", response_model=IncidentResponse)
def update_incident(
    incident_id: int,
    updated: IncidentUpdate,
    db: Session = Depends(get_db),
):
    incident = lock_incident(incident_id, db)

    change_incident_status(incident, updated.status.value)

    # Leaves out fields that were not sent, so a position is never lost by accident
    changes = updated.model_dump(mode="json", exclude={"status"}, exclude_unset=True)

    for field, value in changes.items():
        setattr(incident, field, value)

    db.commit()
    db.refresh(incident)

    return incident


@router.post("/", response_model=IncidentResponse)
def create_incident(data: IncidentCreate, db: Session = Depends(get_db)):

    incident = Incident(
        **data.model_dump(mode="json"),
        # Placeholder: the real number needs the id the database assigns
        incident_number=uuid4().hex[:30],
        status=Status.NEW.value,
    )

    db.add(incident)
    db.flush()

    # The id is unique, so the number is too, however many arrive at once
    incident.incident_number = (
        f"INC-{datetime.now().strftime('%Y%m%d')}-{incident.id:06d}"
    )

    db.commit()
    db.refresh(incident)

    return incident


@router.get("/", response_model=list[IncidentResponse])
def get_incidents(active: bool = False, db: Session = Depends(get_db)):
    query = db.query(Incident)

    if active:
        # Older rows may have no status. SQL would leave them out of a plain !=
        query = query.filter(
            or_(Incident.status.is_(None), Incident.status != Status.CLOSED.value)
        )

    return query.order_by(Incident.id).all()


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident(incident_id: int, db: Session = Depends(get_db)):
    return find_incident(incident_id, db)
