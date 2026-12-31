from fastapi import Depends, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR
from app.dependencies.database import get_db
from app.api.v1.router import api_router
from app.routers import auth
from app.routers.incidents import router as incidents_router
from app.routers import map
from app.routers import (
    alerts,
    assignments,
    geocode,
    live,
    reports,
    responder_app,
    responders,
    subscribers,
    tracker,
    vehicles,
)

app = FastAPI(
    title="Siyeza – Emergency Response and Dispatch",
    version="0.1.0"
)

app.include_router(map.router)
app.include_router(api_router, prefix="/api/v1")
app.include_router(auth.router)
app.include_router(incidents_router)
app.include_router(tracker.router)
app.include_router(vehicles.router)
app.include_router(responders.router)
app.include_router(assignments.router)
app.include_router(geocode.router)
app.include_router(live.router)
app.include_router(reports.router)
app.include_router(responder_app.router)
app.include_router(subscribers.router)
app.include_router(alerts.router)

# The web app responders use on their phones
app.mount("/app", StaticFiles(directory=BASE_DIR / "mobile", html=True))

# The web app subscribers use to ask for help
app.mount("/help", StaticFiles(directory=BASE_DIR / "subscriber", html=True))

@app.get("/")
def root():
    return {
        "message": "Welcome to the Siyeza API"
    }

@app.get("/health")
def health(db: Session = Depends(get_db)):
    """Used by Docker and by monitoring, so it must notice a broken database."""

    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="The database is not available")

    return {
        "status": "healthy"
    }
