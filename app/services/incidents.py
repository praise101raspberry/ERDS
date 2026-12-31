from datetime import datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.schemas.incident import Status


def log_incident(db: Session, **fields) -> Incident:
    """Add a new incident and give it a number. The caller commits."""

    incident = Incident(
        **fields,
        # Placeholder: the real number needs the id the database assigns
        incident_number=uuid4().hex[:30],
        status=Status.NEW.value,
    )

    db.add(incident)
    db.flush()

    # The id is unique, so the number is too, however many arrive at once
    incident.incident_number = (
        f"INC-{datetime.now().strftime('%Y%m%d')}-{incident.id:06d}"
    )

    return incident
