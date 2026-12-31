from enum import Enum

from sqlalchemy import Column, Integer, String

from app.database.database import Base


class Role(str, Enum):
    ADMIN = "admin"
    DISPATCHER = "dispatcher"
    RESPONDER = "responder"
    SUBSCRIBER = "subscriber"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(
        String(20),
        nullable=False,
        default=Role.RESPONDER.value,
        server_default=Role.RESPONDER.value,
    )
