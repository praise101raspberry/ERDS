"""What a responder can see and do from their phone.

Responders only ever see the incident their own vehicle is assigned to.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.dependencies.database import get_db
from app.models.fleet import Responder
from app.models.user import User
from app.schemas.fleet import AssignmentUpdate
from app.schemas.responder_app import MyStatus
from app.services import dispatch
from app.services.live import announce_changes

router = APIRouter(
    prefix="/me", tags=["Responder app"], dependencies=[Depends(announce_changes)]
)


def get_my_status(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> MyStatus:
    responder = db.query(Responder).filter(Responder.user_id == user.id).first()

    if responder is None:
        return MyStatus()

    vehicle = responder.vehicle

    return MyStatus(
        full_name=responder.full_name,
        vehicle=vehicle.call_sign if vehicle else None,
        on_duty=responder.on_duty,
        assignment=(
            vehicle.active_assignment if vehicle and responder.on_duty else None
        ),
    )


@router.get("/assignment", response_model=MyStatus)
def get_my_assignment(status: MyStatus = Depends(get_my_status)):
    return status


@router.put("/assignments/{assignment_id}/status", status_code=204)
def update_my_assignment(
    assignment_id: int,
    data: AssignmentUpdate,
    status: MyStatus = Depends(get_my_status),
    db: Session = Depends(get_db),
):
    if status.assignment is None or status.assignment.id != assignment_id:
        raise HTTPException(
            status_code=409, detail="Your vehicle is no longer on this incident"
        )

    dispatch.advance(assignment_id, data.status.value, db)
