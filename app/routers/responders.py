from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.auth.dependencies import require_dispatcher
from app.dependencies.database import get_db
from app.models.fleet import Responder, Vehicle
from app.models.user import Role, User
from app.schemas.fleet import ResponderData, ResponderResponse
from app.services.live import announce_changes

router = APIRouter(
    prefix="/responders",
    tags=["Responders"],
    dependencies=[Depends(require_dispatcher), Depends(announce_changes)],
)


def save(responder: Responder, data: ResponderData, db: Session) -> Responder:
    if data.vehicle_id is not None and db.get(Vehicle, data.vehicle_id) is None:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    user = None

    if data.username:
        user = db.query(User).filter(User.username == data.username).first()

        if user is None:
            raise HTTPException(status_code=404, detail="Login account not found")

    for field, value in data.model_dump(mode="json", exclude={"username"}).items():
        setattr(responder, field, value)

    responder.user = user
    db.add(responder)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="That login account belongs to another responder",
        )

    return responder


@router.get("/", response_model=list[ResponderResponse])
def list_responders(db: Session = Depends(get_db)):
    return (
        db.query(Responder)
        .options(selectinload(Responder.vehicle), selectinload(Responder.user))
        .order_by(Responder.full_name)
        .all()
    )


@router.get("/available-logins", response_model=list[str])
def list_available_logins(db: Session = Depends(get_db)):
    """Usernames of responder accounts that no responder is using yet."""

    users = (
        db.query(User)
        .outerjoin(Responder, Responder.user_id == User.id)
        .filter(User.role == Role.RESPONDER.value, Responder.id.is_(None))
        .order_by(User.username)
    )

    return [user.username for user in users]


@router.post("/", response_model=ResponderResponse, status_code=201)
def create_responder(data: ResponderData, db: Session = Depends(get_db)):
    return save(Responder(), data, db)


@router.put("/{responder_id}", response_model=ResponderResponse)
def update_responder(
    responder_id: int, data: ResponderData, db: Session = Depends(get_db)
):
    responder = db.get(Responder, responder_id)

    if responder is None:
        raise HTTPException(status_code=404, detail="Responder not found")

    return save(responder, data, db)
