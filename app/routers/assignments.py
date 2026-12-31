from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, selectinload

from app.auth.dependencies import require_dispatcher
from app.dependencies.database import get_db
from app.models.fleet import Assignment
from app.models.user import User
from app.schemas.fleet import AssignmentResponse, AssignmentUpdate, DispatchRequest
from app.services import dispatch
from app.services.live import announce_changes

router = APIRouter(
    prefix="/assignments",
    tags=["Dispatch"],
    dependencies=[Depends(require_dispatcher), Depends(announce_changes)],
)


@router.get("/", response_model=list[AssignmentResponse])
def list_assignments(
    active: bool = False,
    incident_id: int | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Assignment).options(
        selectinload(Assignment.incident), selectinload(Assignment.vehicle)
    )

    if active:
        query = query.filter(Assignment.cleared_at.is_(None))

    if incident_id is not None:
        query = query.filter(Assignment.incident_id == incident_id)

    return query.order_by(Assignment.id).all()


@router.post("/", response_model=list[AssignmentResponse], status_code=201)
def dispatch_units(
    data: DispatchRequest,
    user: User = Depends(require_dispatcher),
    db: Session = Depends(get_db),
):
    return dispatch.dispatch(data.incident_id, data.vehicle_ids, user.username, db)


@router.put("/{assignment_id}/status", response_model=AssignmentResponse)
def update_status(
    assignment_id: int, data: AssignmentUpdate, db: Session = Depends(get_db)
):
    return dispatch.advance(assignment_id, data.status.value, db)
