"""What a subscriber can do from their phone: ask for help, and follow it."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.core.config import CONTROL_ROOM_PHONE
from app.dependencies.database import get_db
from app.models.subscriber import Subscriber
from app.models.user import Role, User
from app.schemas.subscriber import AlertRequest, MyAlerts, PhoneLocation
from app.services import alerts
from app.services.live import announce_changes

require_subscriber = require_roles(Role.SUBSCRIBER)

router = APIRouter(
    prefix="/alerts",
    tags=["Subscriber app"],
    dependencies=[Depends(require_subscriber), Depends(announce_changes)],
)


@router.get("/mine", response_model=MyAlerts)
def get_my_alerts(
    user: User = Depends(require_subscriber), db: Session = Depends(get_db)
):
    subscriber = db.query(Subscriber).filter(Subscriber.user_id == user.id).first()

    if subscriber is None:
        return MyAlerts(control_room_phone=CONTROL_ROOM_PHONE)

    incident = alerts.open_alert(subscriber, db)

    return MyAlerts(
        full_name=subscriber.full_name,
        address=subscriber.address,
        active=subscriber.active,
        control_room_phone=CONTROL_ROOM_PHONE,
        alert=alerts.alert_status(incident) if incident else None,
    )


@router.post("/", status_code=204)
def send_alert(
    data: AlertRequest,
    user: User = Depends(require_subscriber),
    db: Session = Depends(get_db),
):
    """Safe to repeat: a phone that got no answer simply sends it again."""

    alerts.send(user, data.kind, data.location, db)


@router.put("/location", status_code=204)
def add_location(
    location: PhoneLocation,
    user: User = Depends(require_subscriber),
    db: Session = Depends(get_db),
):
    alerts.add_location(user, location, db)


@router.put("/cancel", status_code=204)
def cancel_alert(
    user: User = Depends(require_subscriber), db: Session = Depends(get_db)
):
    alerts.cancel(user, db)
