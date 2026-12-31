from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.fleet import AssignmentStatus, Service


class VehicleData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    call_sign: str = Field(min_length=1, max_length=20)
    service: Service
    in_service: bool = True


class VehicleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    call_sign: str
    service: str
    in_service: bool
    status: str
    incident_number: str | None
    crew: list[str]
    latitude: float | None
    longitude: float | None
    located_at: datetime | None


class ResponderData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(max_length=20)
    service: Service
    on_duty: bool = True
    vehicle_id: int | None = None
    # Login account, needed to share a location
    username: str | None = None


class ResponderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    service: str
    on_duty: bool
    vehicle_id: int | None
    vehicle_call_sign: str | None
    username: str | None


class DispatchRequest(BaseModel):
    incident_id: int
    vehicle_ids: list[int] = Field(min_length=1)


class AssignmentUpdate(BaseModel):
    status: AssignmentStatus


class AssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    incident_number: str
    vehicle_id: int
    vehicle_call_sign: str
    status: str
    assigned_by: str
    assigned_at: datetime
    en_route_at: datetime | None
    on_scene_at: datetime | None
    cleared_at: datetime | None
