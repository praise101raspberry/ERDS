from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_dispatcher
from app.dependencies.database import get_db
from app.models.incident import Incident

router = APIRouter(
    prefix="/map",
    tags=["Map"],
    dependencies=[Depends(require_dispatcher)],
)


@router.get("/incidents")
def get_map_incidents(db: Session = Depends(get_db)):

    incidents = db.query(Incident).all()

    result = []

    for incident in incidents:

        result.append({

            "id": incident.id,
            "incident_number": incident.incident_number,
            "title": incident.incident_type,
            "priority": incident.priority,
            "status": incident.status,

            # Temporary coordinates
            "lat": -25.7479 + (incident.id * 0.004),
            "lng": 28.2293 + (incident.id * 0.004),

        })

    return result