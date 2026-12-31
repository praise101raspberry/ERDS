from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.auth.dependencies import require_dispatcher
from app.dependencies.database import get_db
from app.models.fleet import Assignment, Vehicle
from app.schemas.fleet import VehicleData, VehicleResponse
from app.services.live import announce_changes

router = APIRouter(
    prefix="/vehicles",
    tags=["Vehicles"],
    dependencies=[Depends(require_dispatcher), Depends(announce_changes)],
)


def save(vehicle: Vehicle, db: Session) -> Vehicle:
    db.add(vehicle)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Call sign already exists")

    return vehicle


@router.get("/", response_model=list[VehicleResponse])
def list_vehicles(db: Session = Depends(get_db)):
    return (
        db.query(Vehicle)
        .options(
            selectinload(Vehicle.responders),
            selectinload(Vehicle.active_assignment).selectinload(Assignment.incident),
        )
        .order_by(Vehicle.call_sign)
        .all()
    )


@router.post("/", response_model=VehicleResponse, status_code=201)
def create_vehicle(data: VehicleData, db: Session = Depends(get_db)):
    return save(Vehicle(**data.model_dump(mode="json")), db)


@router.put("/{vehicle_id}", response_model=VehicleResponse)
def update_vehicle(
    vehicle_id: int, data: VehicleData, db: Session = Depends(get_db)
):
    # Locked, so it cannot be dispatched while it is taken out of service
    vehicle = (
        db.query(Vehicle)
        .filter(Vehicle.id == vehicle_id)
        .with_for_update()
        .first()
    )

    if vehicle is None:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    if not data.in_service and vehicle.active_assignment:
        raise HTTPException(
            status_code=409,
            detail=f"{vehicle.call_sign} is at an incident. Clear it first.",
        )

    for field, value in data.model_dump(mode="json").items():
        setattr(vehicle, field, value)

    return save(vehicle, db)
