import math
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from datetime import datetime

from sqlalchemy.orm import Session, selectinload

from app.models.fleet import Assignment
from app.models.incident import Incident
from app.schemas.incident import Priority
from app.schemas.report import IncidentTimes, Performance, Report, VehicleUse


def seconds_until_first(start: datetime, moments: Iterable[datetime | None]):
    reached = [moment for moment in moments if moment is not None]

    return round((min(reached) - start).total_seconds()) if reached else None


def measure(incident: Incident) -> IncidentTimes:
    units = incident.assignments

    return IncidentTimes(
        id=incident.id,
        incident_number=incident.incident_number,
        incident_type=incident.incident_type,
        priority=incident.priority,
        status=incident.status,
        address=incident.address,
        created_at=incident.created_at,
        dispatch_seconds=seconds_until_first(
            incident.created_at, (unit.assigned_at for unit in units)
        ),
        response_seconds=seconds_until_first(
            incident.created_at, (unit.on_scene_at for unit in units)
        ),
        vehicles=sorted({unit.vehicle_call_sign for unit in units}),
    )


def average(values: list[int]) -> int | None:
    return round(sum(values) / len(values)) if values else None


def within_90_percent(values: list[int]) -> int | None:
    """The time that at least 90% of the values are within."""

    return sorted(values)[math.ceil(0.9 * len(values)) - 1] if values else None


def summarise(name: str, incidents: list[IncidentTimes]) -> Performance:
    dispatch = [
        i.dispatch_seconds for i in incidents if i.dispatch_seconds is not None
    ]
    response = [
        i.response_seconds for i in incidents if i.response_seconds is not None
    ]

    return Performance(
        name=name,
        incidents=len(incidents),
        average_dispatch=average(dispatch),
        average_response=average(response),
        response_90_percent=within_90_percent(response),
    )


def group(
    incidents: list[IncidentTimes], key: Callable[[IncidentTimes], str]
) -> list[Performance]:
    groups = defaultdict(list)

    for incident in incidents:
        groups[key(incident)].append(incident)

    return [summarise(name, members) for name, members in sorted(groups.items())]


def build_report(start: datetime, end: datetime, db: Session) -> Report:
    """Report on the incidents logged from start up to, not including, end."""

    rows = (
        db.query(Incident)
        .filter(Incident.created_at >= start, Incident.created_at < end)
        .options(
            selectinload(Incident.assignments).selectinload(Assignment.vehicle)
        )
        .order_by(Incident.id)
        .all()
    )

    incidents = [measure(row) for row in rows]
    sent = Counter(unit.vehicle_call_sign for row in rows for unit in row.assignments)

    urgency = [priority.value for priority in reversed(Priority)]

    return Report(
        total=summarise("All incidents", incidents),
        by_priority=sorted(
            group(incidents, lambda i: i.priority),
            key=lambda p: urgency.index(p.name) if p.name in urgency else -1,
        ),
        by_type=group(incidents, lambda i: i.incident_type),
        by_vehicle=[
            VehicleUse(name=name, times_sent=count)
            for name, count in sent.most_common()
        ],
        incidents=incidents,
    )
