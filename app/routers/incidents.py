from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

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
from app.services.incidents import log_incident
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
    incident = log_incident(db, **data.model_dump(mode="json"))
    db.commit()
    db.refresh(incident)

    return incident


@router.get("/", response_model=list[IncidentResponse])
def get_incidents(active: bool = False, db: Session = Depends(get_db)):
    query = db.query(Incident).options(selectinload(Incident.subscriber))

    if active:
        # Older rows may have no status. SQL would leave them out of a plain !=
        query = query.filter(
            or_(Incident.status.is_(None), Incident.status != Status.CLOSED.value)
        )

    return query.order_by(Incident.id).all()


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident(incident_id: int, db: Session = Depends(get_db)):
    return find_incident(incident_id, db)
