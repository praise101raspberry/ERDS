from sqlalchemy import Boolean, Column, Float, ForeignKey, Integer, String, true
from sqlalchemy.orm import relationship

from app.database.database import Base


class Subscriber(Base):
    """A client who can send an alert from their phone."""

    __tablename__ = "subscribers"

    id = Column(Integer, primary_key=True)
    full_name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=False)
    address = Column(String(200), nullable=False)
    latitude = Column(Float)
    longitude = Column(Float)
    # What a guard needs to get in, for example a gate code or a dog
    notes = Column(String(250), nullable=False)
    active = Column(Boolean, nullable=False, default=True, server_default=true())

    # The account this person logs in with
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)

    user = relationship("User")

    @property
    def username(self) -> str | None:
        return self.user.username if self.user else None
