from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user, require_dispatcher
from app.schemas.tracker import Location

router = APIRouter(prefix="/tracker", tags=["Tracker"])

latest_location = Location(latitude=-25.7479, longitude=28.2293)


@router.post("/location", dependencies=[Depends(get_current_user)])
def update_location(location: Location):

    global latest_location

    latest_location = location

    return {"status": "ok"}


@router.get(
    "/location",
    response_model=Location,
    dependencies=[Depends(require_dispatcher)],
)
def get_location():

    return latest_location
