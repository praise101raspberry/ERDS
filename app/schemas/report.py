from datetime import datetime

from pydantic import BaseModel


class Dashboard(BaseModel):
    open_incidents: int
    critical_incidents: int
    awaiting_dispatch: int
    available_vehicles: int
    active_units: int
    responders_on_duty: int


class Performance(BaseModel):
    """Times are in seconds, and None when nothing was measured."""

    name: str
    incidents: int
    average_dispatch: int | None
    average_response: int | None
    response_90_percent: int | None


class IncidentTimes(BaseModel):
    id: int
    incident_number: str
    incident_type: str
    priority: str
    status: str
    address: str
    created_at: datetime
    # From the call being logged to the first unit being assigned
    dispatch_seconds: int | None
    # From the call being logged to the first unit arriving
    response_seconds: int | None
    vehicles: list[str]


class VehicleUse(BaseModel):
    name: str
    times_sent: int


class Report(BaseModel):
    total: Performance
    by_priority: list[Performance]
    by_type: list[Performance]
    by_vehicle: list[VehicleUse]
    incidents: list[IncidentTimes]
