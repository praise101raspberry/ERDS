from pydantic import BaseModel, ConfigDict


class MyIncident(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_number: str
    incident_type: str
    priority: str
    address: str
    description: str | None
    caller_name: str
    caller_phone: str | None
    latitude: float | None
    longitude: float | None


class MyAssignment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    incident: MyIncident


class MyStatus(BaseModel):
    full_name: str | None = None
    vehicle: str | None = None
    on_duty: bool = False
    assignment: MyAssignment | None = None
