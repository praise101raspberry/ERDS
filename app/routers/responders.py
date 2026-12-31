from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, selectinload

from app.auth.dependencies import require_dispatcher
from app.dependencies.database import get_db
from app.models.fleet import Responder, Vehicle
from app.schemas.fleet import ResponderData, ResponderResponse

router = APIRouter(
    prefix="/responders",
    tags=["Responders"],
    dependencies=[Depends(require_dispatcher)],
)


def save(responder: Responder, data: ResponderData, db: Session) -> Responder:
    if data.vehicle_id is not None and db.get(Vehicle, data.vehicle_id) is None:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    for field, value in data.model_dump(mode="json").items():
        setattr(responder, field, value)

    db.add(responder)
    db.commit()

    return responder


@router.get("/", response_model=list[ResponderResponse])
def list_responders(db: Session = Depends(get_db)):
    return (
        db.query(Responder)
        .options(selectinload(Responder.vehicle))
        .order_by(Responder.full_name)
        .all()
    )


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
