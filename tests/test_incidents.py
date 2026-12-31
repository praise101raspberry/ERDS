import re

import pytest

from app.models.incident import Incident
from tests.test_auth import INCIDENT


def test_create_update_and_read(client, login):
    headers = login("dispatcher")

    created = client.post("/incidents/", json=INCIDENT, headers=headers).json()
    assert created["status"] == "New"
    assert re.fullmatch(r"INC-\d{8}-\d{6}", created["incident_number"])

    update = {**INCIDENT, "status": "En Route", "priority": "Critical"}
    path = f"/incidents/{created['id']}"
    assert client.put(path, json=update, headers=headers).status_code == 200

    incident = client.get(path, headers=headers).json()
    assert (incident["status"], incident["priority"]) == ("En Route", "Critical")


def test_incidents_created_together_get_different_numbers(client, login):
    headers = login("dispatcher")

    numbers = {
        client.post("/incidents/", json=INCIDENT, headers=headers).json()["incident_number"]
        for _ in range(10)
    }
    assert len(numbers) == 10


@pytest.mark.parametrize("field, value", [
    ("priority", "banana"),
    ("incident_type", "Party"),
    ("address", "   "),
    ("description", "x" * 501),
    ("caller_phone", "1" * 21),
])
def test_invalid_incidents_are_rejected(client, login, field, value):
    response = client.post(
        "/incidents/", json={**INCIDENT, field: value}, headers=login("dispatcher")
    )
    assert response.status_code == 422


def test_older_rows_with_unlisted_types_can_still_be_read(client, login, db_factory):
    with db_factory() as db:
        db.add(Incident(
            incident_number="INC-20260712033100",
            caller_name="Test Caller",
            incident_type="Medical Emergency",
            priority="High",
            address="1 Test Street",
        ))
        db.commit()

    response = client.get("/incidents/", headers=login("dispatcher"))
    assert response.json()[0]["incident_type"] == "Medical Emergency"


def test_tracker_validates_and_stores_location(client, login):
    headers = login("dispatcher")

    for bad in ({"foo": 1}, {"latitude": 91, "longitude": 0}):
        assert client.post("/tracker/location", json=bad, headers=headers).status_code == 422

    location = {"latitude": -26.2, "longitude": 28.0}
    client.post("/tracker/location", json=location, headers=headers)
    assert client.get("/tracker/location", headers=headers).json() == location
