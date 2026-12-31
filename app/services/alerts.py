"""Alerts that subscribers send from their phones.

An alert is an ordinary incident, so dispatchers handle it like any other.
"""

import math
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.subscriber import Subscriber
from app.models.user import User
from app.schemas.incident import IncidentType, Priority, Status
from app.schemas.subscriber import (
    AlertKind,
    AlertStatus,
    AlertUnit,
    PhoneLocation,
)
from app.services.dispatch import active_assignments, lock_incident
from app.services.incidents import log_incident

KINDS = {
    AlertKind.PANIC: (IncidentType.PANIC, Priority.CRITICAL),
    AlertKind.MEDICAL: (IncidentType.MEDICAL, Priority.CRITICAL),
    AlertKind.FIRE: (IncidentType.FIRE, Priority.CRITICAL),
    AlertKind.SUSPICIOUS: (IncidentType.SUSPICIOUS, Priority.MEDIUM),
}

# Within this distance, someone is taken to be at their saved address
AT_HOME_KM = 0.2

# Less accurate than this is a guess from the network, and could mislead a guard
WORST_ACCURACY_METRES = 2000

# A vehicle that has not reported for this long could be anywhere
POSITION_IS_OLD = timedelta(minutes=5)


def distance_km(a, b) -> float:
    """The distance between two things that have a latitude and longitude."""

    lat_a, lat_b = math.radians(a.latitude), math.radians(b.latitude)
    half_lat = (lat_b - lat_a) / 2
    half_lon = math.radians(b.longitude - a.longitude) / 2
    h = (
        math.sin(half_lat) ** 2
        + math.cos(lat_a) * math.cos(lat_b) * math.sin(half_lon) ** 2
    )

    return 2 * 6371 * math.asin(math.sqrt(h))


def describe(subscriber: Subscriber, location: PhoneLocation | None) -> dict:
    """Where to send help, saying clearly how certain that is."""

    if location and location.accuracy > WORST_ACCURACY_METRES:
        location = None

    if location is None:
        place = subscriber
        address = subscriber.address
        certainty = (
            "The phone did not give its position. This is the saved address, "
            "so the person may be somewhere else."
        )
    else:
        place = location
        certainty = f"Position from the phone, within about {location.accuracy:.0f} m."
        at_home = (
            subscriber.latitude is not None
            and distance_km(subscriber, location) <= AT_HOME_KM
        )
        address = (
            subscriber.address if at_home
            else f"See map: phone position (home is {subscriber.address})"
        )

    notes = f" Access notes: {subscriber.notes}" if subscriber.notes else ""

    return {
        "address": address,
        "latitude": place.latitude,
        "longitude": place.longitude,
        "description": f"Sent from the subscriber app. {certainty}{notes}",
    }


def open_alert(subscriber: Subscriber, db: Session) -> Incident | None:
    return (
        db.query(Incident)
        .filter(
            Incident.subscriber_id == subscriber.id,
            Incident.status != Status.CLOSED.value,
        )
        .order_by(Incident.id.desc())
        .first()
    )


def find_subscriber(user: User, db: Session) -> Subscriber:
    """The subscriber, locked so that pressing twice cannot send two alerts."""

    subscriber = (
        db.query(Subscriber)
        .filter(Subscriber.user_id == user.id)
        .with_for_update()
        .first()
    )

    if subscriber is None:
        raise HTTPException(
            status_code=409,
            detail="Your login is not set up yet, so no alert was sent.",
        )

    return subscriber


def send(user: User, kind: AlertKind, location: PhoneLocation | None, db: Session):
    """Log an alert, unless this person already has one open."""

    subscriber = find_subscriber(user, db)

    if not subscriber.active:
        raise HTTPException(
            status_code=409,
            detail="Your subscription is not active, so no alert was sent.",
        )

    if open_alert(subscriber, db) is None:
        incident_type, priority = KINDS[kind]
        log_incident(
            db,
            incident_type=incident_type.value,
            priority=priority.value,
            caller_name=subscriber.full_name,
            caller_phone=subscriber.phone,
            subscriber_id=subscriber.id,
            **describe(subscriber, location),
        )

    db.commit()


def find_open_alert(user: User, db: Session) -> tuple[Subscriber, Incident]:
    subscriber = find_subscriber(user, db)
    incident = open_alert(subscriber, db)

    if incident is None:
        raise HTTPException(status_code=409, detail="You have no open alert.")

    return subscriber, lock_incident(incident.id, db)


def add_location(user: User, location: PhoneLocation, db: Session) -> None:
    """Add a position the phone only found after the alert was sent."""

    subscriber, incident = find_open_alert(user, db)
    unknown = describe(subscriber, None)

    # Never overwrite a position, or anything a dispatcher has changed since
    if all(getattr(incident, field) == value for field, value in unknown.items()):
        for field, value in describe(subscriber, location).items():
            setattr(incident, field, value)

    db.commit()


def cancel(user: User, db: Session) -> None:
    """Mark the alert as cancelled. A dispatcher still checks and closes it,

    because someone could be forced to cancel.
    """

    _, incident = find_open_alert(user, db)
    incident.cancelled_at = incident.cancelled_at or datetime.now(timezone.utc)
    db.commit()


def unit_status(assignment, incident: Incident) -> AlertUnit:
    vehicle = assignment.vehicle
    distance = None

    if (
        assignment.status == "En Route"
        and vehicle.located_at is not None
        and incident.latitude is not None
    ):
        located_at = vehicle.located_at

        # SQLite, used for tests, forgets that times are in UTC
        if located_at.tzinfo is None:
            located_at = located_at.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) - located_at < POSITION_IS_OLD:
            distance = round(distance_km(vehicle, incident), 1)

    return AlertUnit(
        call_sign=vehicle.call_sign, status=assignment.status, distance_km=distance
    )


def alert_status(incident: Incident) -> AlertStatus:
    return AlertStatus(
        incident_number=incident.incident_number,
        incident_type=incident.incident_type,
        status=incident.status,
        created_at=incident.created_at,
        cancelled=incident.cancelled_at is not None,
        units=[unit_status(a, incident) for a in active_assignments(incident)],
    )
