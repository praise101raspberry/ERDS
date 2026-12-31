from enum import Enum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    true,
)
from sqlalchemy.orm import relationship

from app.database.database import Base


class Service(str, Enum):
    POLICE = "Police"
    EMS = "EMS"
    FIRE = "Fire"
    SECURITY = "Armed Response"


class AssignmentStatus(str, Enum):
    ASSIGNED = "Assigned"
    EN_ROUTE = "En Route"
    ON_SCENE = "On Scene"
    CLEARED = "Cleared"


class Vehicle(Base):
    __tablename__ = "vehicles"

    id = Column(Integer, primary_key=True)
    call_sign = Column(String(20), unique=True, nullable=False)
    service = Column(String(20), nullable=False)
    in_service = Column(Boolean, nullable=False, default=True, server_default=true())

    # Last known position, sent by a responder in the vehicle
    latitude = Column(Float)
    longitude = Column(Float)
    located_at = Column(DateTime(timezone=True))

    responders = relationship("Responder", back_populates="vehicle")
    active_assignment = relationship(
        "Assignment",
        primaryjoin="and_(Vehicle.id == Assignment.vehicle_id, "
                    "Assignment.cleared_at.is_(None))",
        uselist=False,
        viewonly=True,
    )

    @property
    def status(self) -> str:
        """Worked out from the active assignment, so the two cannot disagree."""

        if self.active_assignment:
            return self.active_assignment.status

        return "Available" if self.in_service else "Out of Service"

    @property
    def incident_number(self) -> str | None:
        if self.active_assignment:
            return self.active_assignment.incident.incident_number

        return None

    @property
    def crew(self) -> list[str]:
        """Names of the responders on duty in this vehicle."""

        return sorted(r.full_name for r in self.responders if r.on_duty)


class Responder(Base):
    __tablename__ = "responders"

    id = Column(Integer, primary_key=True)
    full_name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=False)
    service = Column(String(20), nullable=False)
    on_duty = Column(Boolean, nullable=False, default=True, server_default=true())
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), index=True)

    # The account this person logs in with, if they have one
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)

    vehicle = relationship("Vehicle", back_populates="responders")
    user = relationship("User")

    @property
    def vehicle_call_sign(self) -> str | None:
        return self.vehicle.call_sign if self.vehicle else None

    @property
    def username(self) -> str | None:
        return self.user.username if self.user else None


class Assignment(Base):
    """One vehicle sent to one incident. Kept after clearing, as history."""

    __tablename__ = "assignments"

    id = Column(Integer, primary_key=True)
    incident_id = Column(
        Integer, ForeignKey("incidents.id"), nullable=False, index=True
    )
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    status = Column(String(20), nullable=False)
    assigned_by = Column(String(50), nullable=False)
    assigned_at = Column(DateTime(timezone=True), nullable=False)
    en_route_at = Column(DateTime(timezone=True))
    on_scene_at = Column(DateTime(timezone=True))
    cleared_at = Column(DateTime(timezone=True))

    incident = relationship("Incident", back_populates="assignments")
    vehicle = relationship("Vehicle")

    @property
    def incident_number(self) -> str:
        return self.incident.incident_number

    @property
    def vehicle_call_sign(self) -> str:
        return self.vehicle.call_sign


# The database itself guarantees a vehicle is never sent to two incidents at once
Index(
    "uq_assignments_active_vehicle",
    Assignment.vehicle_id,
    unique=True,
    postgresql_where=Assignment.cleared_at.is_(None),
    sqlite_where=Assignment.cleared_at.is_(None),
)
