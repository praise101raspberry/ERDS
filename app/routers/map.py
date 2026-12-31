from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_dispatcher
from app.dependencies.database import get_db
from app.models.incident import Incident
from app.schemas.incident import Status
from app.schemas.map import MapIncident

router = APIRouter(
    prefix="/map",
    tags=["Map"],
    dependencies=[Depends(require_dispatcher)],
)


@router.get("/incidents", response_model=list[MapIncident])
def get_map_incidents(db: Session = Depends(get_db)):
    """Open incidents that have a position."""

    return (
        db.query(Incident)
        .filter(
            Incident.status != Status.CLOSED.value,
            Incident.latitude.is_not(None),
        )
        .order_by(Incident.id)
        .all()
    )
