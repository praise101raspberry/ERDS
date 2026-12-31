import pytest
from sqlalchemy.exc import IntegrityError

from app.models.fleet import Assignment
from tests.test_auth import INCIDENT, RESPONDER, VEHICLE


class Desk:
    """A dispatcher working through the API."""

    def __init__(self, client, headers):
        self.client = client
        self.headers = headers

    def send(self, method, path, body=None, expect=None):
        response = self.client.request(method, path, json=body, headers=self.headers)
        if expect:
            assert response.status_code == expect, response.text
        else:
            assert response.is_success, response.text
        return response.json()

    def incident(self):
        return self.send("POST", "/incidents/", INCIDENT)["id"]

    def vehicle(self, call_sign, **fields):
        return self.send(
            "POST", "/vehicles/", {**VEHICLE, "call_sign": call_sign, **fields}
        )["id"]

    def dispatch(self, incident, *vehicles, expect=None):
        return self.send(
            "POST", "/assignments/",
            {"incident_id": incident, "vehicle_ids": list(vehicles)}, expect,
        )

    def advance(self, assignment, status, expect=None):
        return self.send(
            "PUT", f"/assignments/{assignment['id']}/status", {"status": status}, expect
        )

    def set_incident(self, incident, status, expect=None):
        return self.send(
            "PUT", f"/incidents/{incident}", {**INCIDENT, "status": status}, expect
        )

    def incident_status(self, incident):
        return self.send("GET", f"/incidents/{incident}")["status"]

    def vehicle_status(self, vehicle):
        return next(
            v["status"] for v in self.send("GET", "/vehicles/") if v["id"] == vehicle
        )


@pytest.fixture
def desk(client, login):
    return Desk(client, login("dispatcher"))


def test_full_response(desk):
    incident, vehicle = desk.incident(), desk.vehicle("AMB-1")
    assert desk.vehicle_status(vehicle) == "Available"

    [unit] = desk.dispatch(incident, vehicle)
    assert (unit["vehicle_call_sign"], unit["assigned_by"]) == ("AMB-1", "dispatcher")

    for status in ("Assigned", "En Route", "On Scene"):
        if status != "Assigned":
            unit = desk.advance(unit, status)
        assert desk.incident_status(incident) == status
        assert desk.vehicle_status(vehicle) == status

    unit = desk.advance(unit, "Cleared")
    assert all(unit[f"{step}_at"] for step in ("assigned", "en_route", "on_scene", "cleared"))

    # The vehicle is free, but only a dispatcher closes the incident
    assert desk.vehicle_status(vehicle) == "Available"
    assert desk.incident_status(incident) == "On Scene"
    desk.set_incident(incident, "Closed")

    assert desk.send("GET", "/assignments/?active=true") == []
    assert len(desk.send("GET", f"/assignments/?incident_id={incident}")) == 1


def test_incident_follows_the_most_advanced_unit(desk):
    incident = desk.incident()
    first, second = desk.dispatch(incident, desk.vehicle("A"), desk.vehicle("B"))

    desk.advance(first, "On Scene")
    desk.advance(second, "En Route")
    assert desk.incident_status(incident) == "On Scene"


def test_incident_needs_dispatch_again_if_every_unit_is_called_off(desk):
    incident = desk.incident()
    [unit] = desk.dispatch(incident, desk.vehicle("A"))

    desk.advance(unit, "Cleared")
    assert desk.incident_status(incident) == "New"


def test_dispatch_is_all_or_nothing(desk):
    free, busy = desk.vehicle("FREE"), desk.vehicle("BUSY")
    desk.dispatch(desk.incident(), busy)

    incident = desk.incident()
    error = desk.dispatch(incident, free, busy, expect=409)
    assert error["detail"] == "BUSY is not available (Assigned)"
    assert desk.vehicle_status(free) == "Available"
    assert desk.incident_status(incident) == "New"


def test_dispatch_refusals(desk):
    vehicle = desk.vehicle("A")
    broken = desk.vehicle("B", in_service=False)
    closed = desk.incident()
    desk.set_incident(closed, "Closed")

    desk.dispatch(closed, vehicle, expect=409)
    desk.dispatch(desk.incident(), broken, expect=409)
    desk.dispatch(desk.incident(), 99, expect=404)
    desk.dispatch(99, vehicle, expect=404)
    desk.dispatch(desk.incident(), expect=422)


def test_units_cannot_go_backwards(desk):
    [unit] = desk.dispatch(desk.incident(), desk.vehicle("A"))
    desk.advance(unit, "On Scene")

    for status in ("En Route", "On Scene"):
        desk.advance(unit, status, expect=409)


def test_closing_an_incident_frees_its_units(desk):
    incident, vehicle = desk.incident(), desk.vehicle("A")
    desk.dispatch(incident, vehicle)

    desk.set_incident(incident, "Closed")
    assert desk.vehicle_status(vehicle) == "Available"


def test_status_cannot_contradict_active_units(desk):
    incident = desk.incident()
    desk.dispatch(incident, desk.vehicle("A"))

    desk.set_incident(incident, "On Scene", expect=409)
    desk.set_incident(incident, "Assigned")


def test_vehicle_rules(desk):
    vehicle = desk.vehicle("A")
    desk.send("POST", "/vehicles/", {**VEHICLE, "call_sign": "A"}, expect=409)

    desk.dispatch(desk.incident(), vehicle)
    out = {**VEHICLE, "call_sign": "A", "in_service": False}
    desk.send("PUT", f"/vehicles/{vehicle}", out, expect=409)


def test_crew_shows_only_people_on_duty(desk):
    vehicle = desk.vehicle("A")
    on = {**RESPONDER, "full_name": "On", "vehicle_id": vehicle}
    created = desk.send("POST", "/responders/", on)
    assert created["vehicle_call_sign"] == "A"
    desk.send("POST", "/responders/", {**on, "full_name": "Off", "on_duty": False})

    assert desk.send("GET", "/vehicles/")[0]["crew"] == ["On"]

    path = f"/responders/{created['id']}"
    assert desk.send("PUT", path, {**on, "vehicle_id": None})["vehicle_call_sign"] is None
    assert desk.send("GET", "/vehicles/")[0]["crew"] == []
    desk.send("PUT", path, {**on, "vehicle_id": 99}, expect=404)


def test_database_refuses_double_dispatch(desk, db_factory):
    vehicle = desk.vehicle("A")
    [unit] = desk.dispatch(desk.incident(), vehicle)

    with db_factory() as db:
        original = db.get(Assignment, unit["id"])
        db.add(Assignment(
            incident_id=desk.incident(), vehicle_id=vehicle, status="Assigned",
            assigned_by="x", assigned_at=original.assigned_at,
        ))
        with pytest.raises(IntegrityError):
            db.commit()
