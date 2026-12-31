from fastapi import APIRouter
from app.database.database import SessionLocal
from app.models.incident import Incident

router = APIRouter(
    prefix="/map",
    tags=["Map"]
)


@router.get("/incidents")
def get_map_incidents():

    db = SessionLocal()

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

    db.close()

    return result