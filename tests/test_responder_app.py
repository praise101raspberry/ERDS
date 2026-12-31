import re

import pytest

from tests.test_auth import INCIDENT, RESPONDER
from tests.test_dispatch import Desk


@pytest.fixture
def desk(client, login):
    return Desk(client, login("dispatcher"))


@pytest.fixture
def phone(client, login):
    return Desk(client, login("responder"))


def test_responder_works_through_an_incident(desk, phone):
    assert phone.send("GET", "/me/assignment") == {
        "full_name": None, "vehicle": None, "on_duty": False, "assignment": None
    }

    vehicle = desk.vehicle("AMB-1")
    record = {**RESPONDER, "username": "responder", "vehicle_id": vehicle}
    responder = desk.send("POST", "/responders/", record)["id"]

    status = phone.send("GET", "/me/assignment")
    assert (status["vehicle"], status["assignment"]) == ("AMB-1", None)

    incident = desk.incident()
    [unit] = desk.dispatch(incident, vehicle)

    mine = phone.send("GET", "/me/assignment")["assignment"]
    assert (mine["id"], mine["status"]) == (unit["id"], "Assigned")
    assert mine["incident"]["address"] == INCIDENT["address"]

    path = f"/me/assignments/{unit['id']}/status"

    def set_status(status):
        return phone.client.put(
            path, json={"status": status}, headers=phone.headers
        ).status_code

    assert set_status("On Scene") == 204
    assert desk.incident_status(incident) == "On Scene"
    assert set_status("En Route") == 409

    # Off duty, the incident is hidden and cannot be changed
    desk.send("PUT", f"/responders/{responder}", {**record, "on_duty": False})
    assert phone.send("GET", "/me/assignment")["assignment"] is None
    assert set_status("Cleared") == 409
    desk.send("PUT", f"/responders/{responder}", record)

    assert set_status("Cleared") == 204
    assert phone.send("GET", "/me/assignment")["assignment"] is None


def test_responder_cannot_touch_another_vehicle(desk, phone):
    mine, other = desk.vehicle("MINE"), desk.vehicle("OTHER")
    desk.send(
        "POST", "/responders/",
        {**RESPONDER, "username": "responder", "vehicle_id": mine},
    )
    [unit] = desk.dispatch(desk.incident(), other)

    assert phone.send("GET", "/me/assignment")["assignment"] is None
    phone.send(
        "PUT", f"/me/assignments/{unit['id']}/status", {"status": "Cleared"}, expect=409
    )
    assert desk.vehicle_status(other) == "Assigned"


def test_app_files_are_served(client):
    for path, kind in {
        "/app/": "text/html",
        "/app/app.js": "javascript",
        "/app/sw.js": "javascript",
        "/app/manifest.webmanifest": "manifest+json",
        "/app/icons/icon-192.png": "image/png",
        "/app/icons/logo.svg": "image/svg+xml",
    }.items():
        response = client.get(path)
        assert response.status_code == 200
        assert kind in response.headers["content-type"], path


def test_files_stored_for_offline_use_exist(client):
    # One missing file would stop the whole app from being stored
    files = re.search(r"FILES = \[(.*?)\]", client.get("/app/sw.js").text, re.S)
    names = re.findall(r'"([^"]+)"', files[1])
    assert "app.js" in names

    for name in names:
        assert client.get(f"/app/{name}").status_code == 200, name
