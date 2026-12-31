from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.map import Latitude, Location, Longitude


class SubscriberData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=1, max_length=20)
    address: str = Field(min_length=1, max_length=200)
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    notes: str = Field(default="", max_length=250)
    active: bool = True
    username: str | None = None

    @model_validator(mode="after")
    def check_position(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must be given together")

        return self


class SubscriberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    address: str
    latitude: float | None
    longitude: float | None
    notes: str
    active: bool
    username: str | None


class AlertKind(str, Enum):
    PANIC = "panic"
    MEDICAL = "medical"
    FIRE = "fire"
    SUSPICIOUS = "suspicious"


class PhoneLocation(Location):
    # In metres, as phones report it
    accuracy: float = Field(ge=0)


class AlertRequest(BaseModel):
    kind: AlertKind
    location: PhoneLocation | None = None


class AlertUnit(BaseModel):
    call_sign: str
    status: str
    # A distance and not a position, so guards cannot be followed
    distance_km: float | None


class AlertStatus(BaseModel):
    incident_number: str
    incident_type: str
    status: str
    created_at: datetime
    cancelled: bool
    units: list[AlertUnit]


class MyAlerts(BaseModel):
    full_name: str | None = None
    address: str | None = None
    active: bool = False
    control_room_phone: str
    alert: AlertStatus | None = None
