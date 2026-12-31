from datetime import datetime, timedelta, timezone

import pytest

from app.models.fleet import Assignment, Responder, Vehicle
from app.models.incident import Incident
from app.services.reports import average, within_90_percent

START = datetime(2026, 3, 1, 8, 0, tzinfo=timezone.utc)
MARCH = {"start": "2026-03-01T00:00:00Z", "end": "2026-04-01T00:00:00Z"}


@pytest.fixture
def staff(login):
    return login("dispatcher")


@pytest.fixture
def add(db_factory):
    """Add an incident, with units as (vehicle id, assigned, on scene, cleared)

    Times are in seconds after the incident was logged.
    """

    def add_incident(units=(), created_at=START, **fields):
        def moment(seconds):
            return None if seconds is None else created_at + timedelta(seconds=seconds)

        with db_factory() as db:
            number = db.query(Incident).count() + 1
            db.add(Incident(
                incident_number=f"INC-{number}",
                caller_name="Private Name",
                caller_phone="0123456789",
                address="1 Test Street",
                created_at=created_at,
                assignments=[
                    Assignment(
                        vehicle_id=vehicle, status="Cleared", assigned_by="x",
                        assigned_at=moment(assigned), on_scene_at=moment(on_scene),
                        cleared_at=moment(cleared),
                    )
                    for vehicle, assigned, on_scene, cleared in units
                ],
                **{"incident_type": "Fire", "priority": "High", "status": "Closed",
                   **fields},
            ))
            db.commit()

    with db_factory() as db:
        for call_sign in ("A", "B", "C"):
            db.add(Vehicle(call_sign=call_sign, service="Fire", in_service=call_sign != "C"))
        db.add(Responder(full_name="On", phone="", service="Fire"))
        db.add(Responder(full_name="Off", phone="", service="Fire", on_duty=False))
        db.commit()

    return add_incident


def test_report_measures_the_first_unit(client, staff, add):
    # The first unit sent was called off, and the second to be sent arrived
    add([(1, 60, None, 90), (2, 100, 400, 900)])
    add([(1, 120, 600, 900)], priority="Critical", incident_type="Medical")
    add(status="New")

    response = client.get("/reports", params=MARCH, headers=staff)
    report = response.json()

    assert report["total"] == {
        "name": "All incidents", "incidents": 3, "average_dispatch": 90,
        "average_response": 500, "response_90_percent": 600,
    }
    assert [p["name"] for p in report["by_priority"]] == ["Critical", "High"]
    assert [(t["name"], t["incidents"]) for t in report["by_type"]] == [
        ("Fire", 2), ("Medical", 1)
    ]
    assert report["by_vehicle"] == [
        {"name": "A", "times_sent": 2}, {"name": "B", "times_sent": 1}
    ]

    first, _, waiting = report["incidents"]
    assert (first["dispatch_seconds"], first["response_seconds"]) == (60, 400)
    assert first["vehicles"] == ["A", "B"]
    assert waiting["response_seconds"] is None

    # Reports get exported and shared, so they leave out who called
    assert "Private Name" not in response.text
    assert "0123456789" not in response.text


def test_report_period_respects_time_zones(client, staff, add):
    # 1 March 00:30 in South Africa is still 28 February in UTC
    add(created_at=datetime(2026, 2, 28, 22, 30, tzinfo=timezone.utc))
    # The end of the period is not included
    add(created_at=datetime(2026, 3, 31, 22, 0, tzinfo=timezone.utc))

    period = {"start": "2026-03-01T00:00:00+02:00", "end": "2026-04-01T00:00:00+02:00"}
    report = client.get("/reports", params=period, headers=staff).json()
    assert [i["incident_number"] for i in report["incidents"]] == ["INC-1"]


@pytest.mark.parametrize("start, end", [
    ("2026-03-02T00:00:00Z", "2026-03-01T00:00:00Z"),
    ("2020-01-01T00:00:00Z", "2026-01-01T00:00:00Z"),
    ("2026-03-01T00:00:00", "2026-03-02T00:00:00"),
])
def test_invalid_periods_are_rejected(client, staff, start, end):
    response = client.get(
        "/reports", params={"start": start, "end": end}, headers=staff
    )
    assert response.status_code == 422


def test_averages():
    assert average([]) is None
    assert within_90_percent([]) is None
    assert within_90_percent([7]) == 7
    assert within_90_percent(list(range(1, 11))) == 9
    assert within_90_percent(list(range(1, 12))) == 10


def test_dashboard(client, staff, add):
    add([(1, 60, None, None)], status="Assigned", priority="Critical")
    add(status="New")
    add(priority="Critical")

    assert client.get("/dashboard", headers=staff).json() == {
        "open_incidents": 2,
        "critical_incidents": 1,
        "awaiting_dispatch": 1,
        "available_vehicles": 1,
        "active_units": 1,
        "responders_on_duty": 1,
    }
