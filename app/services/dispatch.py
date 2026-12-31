"""The rules for sending units to incidents.

While units are active, an incident's status follows the most advanced one.
Every change locks the incident first, so two dispatchers working on the same
incident cannot overwrite each other.
"""

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.fleet import Assignment, AssignmentStatus, Vehicle
from app.models.incident import Incident
from app.schemas.incident import Status

ORDER = [status.value for status in AssignmentStatus]

TIMESTAMPS = {
    AssignmentStatus.EN_ROUTE.value: "en_route_at",
    AssignmentStatus.ON_SCENE.value: "on_scene_at",
    AssignmentStatus.CLEARED.value: "cleared_at",
}


def lock_incident(incident_id: int, db: Session) -> Incident:
    incident = (
        db.query(Incident)
        .filter(Incident.id == incident_id)
        .populate_existing()
        .with_for_update()
        .first()
    )

    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    return incident


def active_assignments(incident: Incident) -> list[Assignment]:
    return [a for a in incident.assignments if a.cleared_at is None]


def follow_units(incident: Incident) -> None:
    """Set the incident's status from its units."""

    active = active_assignments(incident)

    if active:
        incident.status = max((a.status for a in active), key=ORDER.index)
    elif not any(a.on_scene_at for a in incident.assignments):
        # Every unit was called off before arriving: it needs dispatching again
        incident.status = Status.NEW.value

    # Otherwise units attended and left, and a dispatcher decides when to close it


def set_assignment_status(assignment: Assignment, status: str) -> None:
    assignment.status = status
    setattr(assignment, TIMESTAMPS[status], datetime.now(timezone.utc))


def dispatch(
    incident_id: int, vehicle_ids: list[int], username: str, db: Session
) -> list[Assignment]:
    """Send every vehicle to the incident, or none of them."""

    incident = lock_incident(incident_id, db)

    if incident.status == Status.CLOSED.value:
        raise HTTPException(status_code=409, detail="This incident is closed")

    wanted = set(vehicle_ids)

    vehicles = (
        db.query(Vehicle)
        .filter(Vehicle.id.in_(wanted))
        .order_by(Vehicle.id)
        .populate_existing()
        .with_for_update()
        .all()
    )

    if len(vehicles) != len(wanted):
        raise HTTPException(status_code=404, detail="Vehicle not found")

    for vehicle in vehicles:
        if vehicle.status != "Available":
            raise HTTPException(
                status_code=409,
                detail=f"{vehicle.call_sign} is not available ({vehicle.status})",
            )

    assignments = [
        Assignment(
            incident=incident,
            vehicle=vehicle,
            status=AssignmentStatus.ASSIGNED.value,
            assigned_by=username,
            assigned_at=datetime.now(timezone.utc),
        )
        for vehicle in vehicles
    ]

    db.add_all(assignments)
    follow_units(incident)
    db.commit()

    return assignments


def advance(assignment_id: int, status: str, db: Session) -> Assignment:
    """Move a unit forward: Assigned, En Route, On Scene, Cleared."""

    assignment = db.get(Assignment, assignment_id)

    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")

    incident = lock_incident(assignment.incident_id, db)
    db.refresh(assignment)

    if ORDER.index(status) <= ORDER.index(assignment.status):
        raise HTTPException(
            status_code=409,
            detail=f"{assignment.vehicle_call_sign} is already {assignment.status}",
        )

    set_assignment_status(assignment, status)
    follow_units(incident)
    db.commit()

    return assignment


def change_incident_status(incident: Incident, status: str) -> None:
    """Apply a status a dispatcher chose by hand. Closing clears all units."""

    active = active_assignments(incident)

    if status == Status.CLOSED.value:
        for assignment in active:
            set_assignment_status(assignment, AssignmentStatus.CLEARED.value)

    elif active and status != incident.status:
        raise HTTPException(
            status_code=409,
            detail=(
                f"This incident is {incident.status} because units are assigned. "
                "Update the units on the Dispatch page instead."
            ),
        )

    incident.status = status
