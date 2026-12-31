from fastapi import FastAPI

from app.api.v1.router import api_router
from app.routers import auth
from app.routers.incidents import router as incidents_router
from app.routers import map
from app.routers import (
    assignments,
    geocode,
    live,
    reports,
    responders,
    tracker,
    vehicles,
)

app = FastAPI(
    title="Emergency Response and Dispatch System",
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

@app.get("/")
def root():
    return {
        "message": "Welcome to ERDS API"
    }

@app.get("/health")
def health():
    return {
        "status": "healthy"
    }
    