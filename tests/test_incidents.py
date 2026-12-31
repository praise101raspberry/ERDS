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


def test_active_filter_leaves_out_only_closed_incidents(client, login, db_factory):
    headers = login("dispatcher")

    with db_factory() as db:
        for number, status in enumerate(["New", "On Scene", "Closed", "Older"]):
            db.add(Incident(**INCIDENT, incident_number=str(number), status=status))
        db.commit()

        # Older rows may have no status, and must not disappear
        db.query(Incident).filter_by(status="Older").update({"status": None})
        db.commit()

    def numbers(path):
        response = client.get(path, headers=headers)
        return [incident["incident_number"] for incident in response.json()]

    assert numbers("/incidents/?active=true") == ["0", "1", "3"]
    assert numbers("/incidents/") == ["0", "1", "2", "3"]
