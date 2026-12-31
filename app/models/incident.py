from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database.database import Base


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    incident_number = Column(String(30), unique=True, nullable=False)
    caller_name = Column(String(100), nullable=False)
    caller_phone = Column(String(20))
    incident_type = Column(String(100), nullable=False)
    priority = Column(String(20), nullable=False)
    address = Column(String(255), nullable=False)
    latitude = Column(Float)
    longitude = Column(Float)
    description = Column(String(500))
    status = Column(String(30), default="New")

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Set when a subscriber sent this from their phone
    subscriber_id = Column(Integer, ForeignKey("subscribers.id"), index=True)
    cancelled_at = Column(DateTime(timezone=True))

    assignments = relationship("Assignment", back_populates="incident")
    subscriber = relationship("Subscriber")

    @property
    def subscriber_name(self) -> str | None:
        return self.subscriber.full_name if self.subscriber else None
