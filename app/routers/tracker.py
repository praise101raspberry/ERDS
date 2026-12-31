from fastapi import APIRouter

router = APIRouter(prefix="/tracker", tags=["Tracker"])

latest_location = {
    "latitude": -25.7479,
    "longitude": 28.2293
}


@router.post("/location")
def update_location(location: dict):

    global latest_location

    latest_location = location

    print("GPS Updated:", latest_location)

    return {"status": "ok"}


@router.get("/location")
def get_location():

    return latest_location