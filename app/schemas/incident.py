from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.map import Latitude, Longitude


class IncidentType(str, Enum):
    MEDICAL = "Medical"
    FIRE = "Fire"
    MOTOR_VEHICLE_ACCIDENT = "Motor Vehicle Accident"
    CRIME = "Crime"
    RESCUE = "Rescue"
    ALARM = "Alarm Activation"
    PANIC = "Panic Button"
    SUSPICIOUS = "Suspicious Activity"
    OTHER = "Other"


class Priority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class Status(str, Enum):
    NEW = "New"
    ASSIGNED = "Assigned"
    EN_ROUTE = "En Route"
    ON_SCENE = "On Scene"
    CLOSED = "Closed"


class IncidentFields(BaseModel):
    """Fields a dispatcher can set, limited to what the database can store."""

    model_config = ConfigDict(str_strip_whitespace=True)

    # Caller details may be blank: callers can be anonymous
    caller_name: str = Field(max_length=100)
    caller_phone: str = Field(max_length=20)
    priority: Priority
    address: str = Field(min_length=1, max_length=255)
    description: str = Field(max_length=500)
    latitude: Latitude | None = None
    longitude: Longitude | None = None

    @model_validator(mode="after")
    def check_position(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must be given together")

        return self


class IncidentCreate(IncidentFields):
    incident_type: IncidentType


class IncidentUpdate(IncidentFields):
    status: Status


class IncidentResponse(BaseModel):
    # Plain strings, so older rows with other values can still be read
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_number: str
    caller_name: str
    caller_phone: str | None
    incident_type: str
    priority: str
    address: str
    description: str | None
    status: str | None
    latitude: float | None
    longitude: float | None
    # Only for alerts sent from the subscriber app
    subscriber_name: str | None
    cancelled_at: datetime | None
