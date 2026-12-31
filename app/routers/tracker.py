from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.dependencies.database import get_db
from app.models.fleet import Responder
from app.models.user import User
from app.schemas.fleet import VehicleResponse
from app.schemas.map import Location
from app.services import live

router = APIRouter(prefix="/tracker", tags=["Tracker"])


@router.post("/location")
def update_location(
    location: Location,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record where the vehicle of the logged-in responder is."""

    responder = db.query(Responder).filter(Responder.user_id == user.id).first()

    if responder is None or responder.vehicle is None or not responder.on_duty:
        raise HTTPException(
            status_code=409,
            detail="You are not on duty in a vehicle, so your location was not saved",
        )

    vehicle = responder.vehicle
    vehicle.latitude = location.latitude
    vehicle.longitude = location.longitude
    vehicle.located_at = datetime.now(timezone.utc)
    db.commit()

    # Consoles move the marker from this alone, without reloading everything
    background.add_task(live.broadcast, {
        "type": "moved",
        "vehicle": VehicleResponse.model_validate(vehicle).model_dump(mode="json"),
    })

    return {"status": "ok"}
