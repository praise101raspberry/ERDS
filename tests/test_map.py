import asyncio
import time

import httpx
import pytest
from starlette.websockets import WebSocketDisconnect

from app.auth import jwt_handler
from app.services import geocoder, live
from tests.conftest import PASSWORD
from tests.test_auth import INCIDENT, LOCATION, RESPONDER, VEHICLE


@pytest.fixture
def staff(login):
    return login("dispatcher")


# Positions


def test_map_shows_open_incidents_with_a_position(client, staff):
    def create(**fields):
        return client.post(
            "/incidents/", json={**INCIDENT, **fields}, headers=staff
        ).json()["id"]

    create()
    closed = create(**LOCATION)
    shown = create(**LOCATION)

    # An update without a position keeps the position
    client.put(
        f"/incidents/{closed}", json={**INCIDENT, "status": "Closed"}, headers=staff
    )
    client.put(
        f"/incidents/{shown}", json={**INCIDENT, "status": "New"}, headers=staff
    )

    [incident] = client.get("/map/incidents", headers=staff).json()
    assert incident["id"] == shown
    assert {key: incident[key] for key in LOCATION} == LOCATION


@pytest.mark.parametrize("position", [
    {"latitude": 91, "longitude": 0},
    {"latitude": -25.7},
])
def test_invalid_positions_are_rejected(client, staff, position):
    response = client.post(
        "/incidents/", json={**INCIDENT, **position}, headers=staff
    )
    assert response.status_code == 422


# Tracking


@pytest.fixture
def crew(client, staff, login):
    """A responder on duty in a vehicle: (their headers, change their record)"""

    headers = login("responder")
    vehicle = client.post("/vehicles/", json=VEHICLE, headers=staff).json()["id"]
    record = {**RESPONDER, "username": "responder", "vehicle_id": vehicle}
    created = client.post("/responders/", json=record, headers=staff).json()
    assert created["username"] == "responder"

    def change(**fields):
        response = client.put(
            f"/responders/{created['id']}", json={**record, **fields}, headers=staff
        )
        assert response.status_code == 200

    return headers, change


def test_responder_location_moves_their_vehicle(client, staff, crew):
    headers, change = crew

    assert client.post("/tracker/location", json=LOCATION, headers=headers).is_success

    [vehicle] = client.get("/vehicles/", headers=staff).json()
    assert {key: vehicle[key] for key in LOCATION} == LOCATION
    assert vehicle["located_at"]

    for fields in ({"on_duty": False}, {"vehicle_id": None}, {"username": None}):
        change(**fields)
        response = client.post("/tracker/location", json=LOCATION, headers=headers)
        assert response.status_code == 409

    for bad in ({"foo": 1}, {"latitude": 91, "longitude": 0}):
        response = client.post("/tracker/location", json=bad, headers=headers)
        assert response.status_code == 422


def test_login_account_rules(client, staff, crew, add_user):
    # Leaves out logins in use, and people who are not responders
    add_user("spare", "responder")
    available = client.get("/responders/available-logins", headers=staff).json()
    assert available == ["spare"]

    for username, status in (("responder", 409), ("nobody", 404)):
        response = client.post(
            "/responders/", json={**RESPONDER, "username": username}, headers=staff
        )
        assert response.status_code == status


# Live updates


def test_consoles_hear_about_changes(client, staff, crew):
    headers, _ = crew

    with client.websocket_connect("/live", headers=staff) as console:
        # Reading and failed changes are not announced
        client.get("/incidents/", headers=staff)
        client.put("/vehicles/99", json=VEHICLE, headers=staff)

        client.post("/tracker/location", json=LOCATION, headers=headers)
        message = console.receive_json()
        assert message["type"] == "moved"
        assert message["vehicle"]["call_sign"] == VEHICLE["call_sign"]
        assert message["vehicle"]["latitude"] == LOCATION["latitude"]

        client.post("/incidents/", json=INCIDENT, headers=staff)
        assert console.receive_json() == {"type": "changed"}

    assert not live._consoles


def test_live_updates_need_a_dispatcher(client, login):
    for headers in ({}, {"Authorization": "Bearer wrong"}, login("responder")):
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/live", headers=headers):
                pass


def test_live_updates_stop_when_the_login_expires(
    client, staff, token_for, monkeypatch
):
    monkeypatch.setattr(jwt_handler, "ACCESS_TOKEN_EXPIRE_MINUTES", 2 / 60)
    token = token_for("dispatcher")

    headers = {"Authorization": f"Bearer {token}"}
    with client.websocket_connect("/live", headers=headers) as console:
        with pytest.raises(WebSocketDisconnect) as closed:
            console.receive_json()

    assert closed.value.code == 4401


def test_live_updates_stop_when_the_password_changes(client, staff, login):
    admin = login("admin")
    ids = {
        user["username"]: user["id"]
        for user in client.get("/api/v1/users", headers=admin).json()
    }

    with client.websocket_connect("/live", headers=admin) as other:
        with client.websocket_connect("/live", headers=staff) as console:
            response = client.put(
                f"/api/v1/users/{ids['dispatcher']}/password",
                json={"password": "brand-new-pass"},
                headers=admin,
            )
            assert response.status_code == 204

            with pytest.raises(WebSocketDisconnect) as closed:
                console.receive_json()

        assert closed.value.code == 4401

        # The old login cannot connect again, and other people stay connected
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/live", headers=staff):
                pass

        client.post("/incidents/", json=INCIDENT, headers=admin)
        assert other.receive_json() == {"type": "changed"}

        # Changing your own password does the same
        client.put(
            "/auth/password",
            json={"current_password": PASSWORD, "new_password": "brand-new-pass"},
            headers=admin,
        )
        with pytest.raises(WebSocketDisconnect):
            other.receive_json()

    assert not live._consoles


def test_a_console_that_falls_behind_is_told_to_reload():
    async def scenario():
        queue = live.connect("dispatcher")
        for number in range(live.MAX_WAITING + 1):
            await live.broadcast({"type": "moved", "number": number})
        live.disconnect(queue)
        return [queue.get_nowait() for _ in range(queue.qsize())]

    assert asyncio.run(scenario()) == [live.CHANGED]


# Address lookup


@pytest.fixture
def lookup(monkeypatch):
    """Replaces the outside service. Returns the list of requests made to it."""

    requests = []

    def get(url, **options):
        requests.append(options)
        return httpx.Response(
            200,
            json=[{"display_name": "Somewhere", "lat": "-25.7", "lon": "28.2"}],
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(geocoder.httpx, "get", get)
    geocoder._search.cache_clear()
    yield requests
    geocoder._search.cache_clear()


def search(client, staff, address="1 Test Street"):
    return client.post("/geocode/", json={"address": address}, headers=staff)


def test_address_lookup_sends_only_the_address_and_caches(client, staff, lookup):
    for _ in range(2):
        assert search(client, staff).json() == [{"name": "Somewhere", **LOCATION}]

    [request] = lookup
    assert request["params"] == {
        "q": "1 Test Street", "format": "jsonv2", "limit": 5, "countrycodes": "za"
    }


def test_address_lookup_waits_between_requests(client, staff, lookup):
    start = time.monotonic()
    search(client, staff, "First Street")
    search(client, staff, "Second Street")
    assert time.monotonic() - start >= geocoder.SECONDS_BETWEEN_REQUESTS


def test_address_lookup_problems_are_explained(client, staff, lookup, monkeypatch):
    def fail(*args, **options):
        raise httpx.ConnectTimeout("too slow")

    monkeypatch.setattr(geocoder.httpx, "get", fail)
    response = search(client, staff)
    assert response.status_code == 502
    assert "Click the map" in response.json()["detail"]

    monkeypatch.setattr(geocoder, "GEOCODER_URL", "")
    assert search(client, staff).status_code == 503
