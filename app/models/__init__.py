# Import every model, so relationships between them always resolve
from app.models import fleet, incident, subscriber, user  # noqa: F401
