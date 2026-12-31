import re
from datetime import datetime, timezone

import pytest

from app.models.fleet import Vehicle
from app.models.user import User
from app.routers import auth
from tests.conftest import PASSWORD
from tests.test_dispatch import Desk

HOME = {"latitude": -25.75, "longitude": 28.24}
RECORD = {
    "full_name": "Sample Client", "phone": "000", "address": "4 Test Street",
    "notes": "Gate code 1", "username": "subscriber", **HOME,
}


@pytest.fixture
def desk(client, login):
    return Desk(client, login("dispatcher"))


@pytest.fixture
def phone(client, login):
    return Desk(client, login("subscriber"))


@pytest.fixture
def subscriber(desk, phone):
    return desk.send("POST", "/subscribers/", RECORD)


def press(phone, kind="panic", location=None, expect=204):
    response = phone.client.post(
        "/alerts/", json={"kind": kind, "location": location}, headers=phone.headers
    )
    assert response.status_code == expect, response.text
    return response


def put(phone, path, body=None):
    return phone.client.put(path, json=body, headers=phone.headers).status_code


def mine(phone):
    return phone.send("GET", "/alerts/mine")["alert"]


def incidents(desk):
    return desk.send("GET", "/incidents/")


def test_help_from_the_button_to_the_end(desk, phone, subscriber, db_factory):
    assert mine(phone) is None
    press(phone, location={**HOME, "accuracy": 10})

    [incident] = incidents(desk)
    assert (incident["incident_type"], incident["priority"]) == ("Panic Button", "Critical")
    assert incident["caller_name"] == incident["subscriber_name"] == "Sample Client"
    assert incident["address"] == "4 Test Street"
    assert "within about 10 m" in incident["description"]
    assert "Gate code 1" in incident["description"]
    assert mine(phone)["status"] == "New"

    vehicle = desk.vehicle("ALPHA-1", service="Armed Response")
    [unit] = desk.dispatch(incident["id"], vehicle)
    desk.advance(unit, "En Route")

    # Without a recent position there is no distance to show
    assert mine(phone)["units"] == [
        {"call_sign": "ALPHA-1", "status": "En Route", "distance_km": None}
    ]

    with db_factory() as db:
        saved = db.get(Vehicle, vehicle)
        saved.latitude, saved.longitude = -25.77, 28.24
        saved.located_at = datetime.now(timezone.utc)
        db.commit()

    # Two hundredths of a degree of latitude
    assert mine(phone)["units"][0]["distance_km"] == 2.2

    desk.advance(unit, "On Scene")
    assert mine(phone)["status"] == "On Scene"
    desk.send("PUT", f"/incidents/{incident['id']}", {
        key: incident[key] for key in (
            "caller_name", "caller_phone", "priority", "address", "description")
    } | {"status": "Closed"})
    assert mine(phone) is None

    # And the next emergency is a new incident
    press(phone, "medical")
    assert incidents(desk)[1]["incident_type"] == "Medical"


def test_sending_twice_makes_one_incident(desk, phone, subscriber):
    press(phone)
    press(phone, "fire")
    assert len(incidents(desk)) == 1


def test_it_is_clear_when_the_position_is_not_certain(desk, phone, subscriber):
    press(phone, location={"latitude": -26.5, "longitude": 27.0, "accuracy": 9000})

    [incident] = incidents(desk)
    assert (incident["latitude"], incident["address"]) == (HOME["latitude"], "4 Test Street")
    assert "may be somewhere else" in incident["description"]

    # Found a moment later, away from home
    away = {"latitude": -25.8, "longitude": 28.3, "accuracy": 20}
    assert put(phone, "/alerts/location", away) == 204
    [incident] = incidents(desk)
    assert (incident["latitude"], incident["longitude"]) == (-25.8, 28.3)
    assert incident["address"] == "See map: phone position (home is 4 Test Street)"

    # Only the first position counts, so a dispatcher's changes are kept
    assert put(phone, "/alerts/location", {**HOME, "accuracy": 5}) == 204
    assert incidents(desk)[0]["latitude"] == -25.8


def test_cancelling_leaves_the_decision_to_the_dispatcher(desk, phone, subscriber):
    assert put(phone, "/alerts/cancel") == 409
    press(phone)
    assert put(phone, "/alerts/cancel") == 204

    [incident] = incidents(desk)
    assert incident["cancelled_at"]
    assert incident["status"] == "New"
    assert mine(phone)["cancelled"] is True


def test_who_can_send_alerts(client, desk, phone):
    assert "not set up" in press(phone, expect=409).json()["detail"]

    record = desk.send("POST", "/subscribers/", RECORD)
    desk.send("PUT", f"/subscribers/{record['id']}", {**RECORD, "active": False})
    assert "not active" in press(phone, expect=409).json()["detail"]
    assert incidents(desk) == []

    # A subscriber sees nothing else
    for path in ("/incidents/", "/vehicles/", "/subscribers/", "/map/incidents"):
        phone.send("GET", path, expect=403)


def test_subscriber_records(desk, phone, add_user):
    assert desk.send("GET", "/subscribers/available-logins") == ["subscriber"]
    desk.send("POST", "/subscribers/", RECORD)
    assert desk.send("GET", "/subscribers/available-logins") == []

    desk.send("POST", "/subscribers/", RECORD, expect=409)
    desk.send("POST", "/subscribers/", {**RECORD, "username": "dispatcher"}, expect=404)
    desk.send("POST", "/subscribers/", {**RECORD, "phone": " "}, expect=422)


def test_subscribers_stay_logged_in(client, add_user, db_factory, monkeypatch):
    user_id = add_user("someone", "subscriber")
    login = client.post(
        "/auth/login", json={"username": "someone", "password": PASSWORD}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {login}"}

    # Longer than the limit for staff
    monkeypatch.setattr(auth, "MAX_LOGIN_SECONDS", -1)
    assert client.post("/auth/refresh", headers=headers).status_code == 200

    payload = auth.create_access_token.__globals__["jwt"].get_unverified_claims(login)
    assert payload["exp"] - datetime.now(timezone.utc).timestamp() > 50 * 24 * 60 * 60

    # But a long login never becomes a long login for staff
    with db_factory() as db:
        db.get(User, user_id).role = "admin"
        db.commit()
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_subscriber_app_files_are_served(client):
    assert "text/html" in client.get("/help/").headers["content-type"]
    files = re.search(r"FILES = \[(.*?)\]", client.get("/help/sw.js").text, re.S)
    for name in re.findall(r'"([^"]+)"', files[1]):
        assert client.get(f"/help/{name}").status_code == 200, name
