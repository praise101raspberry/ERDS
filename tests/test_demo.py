import asyncio
import ssl
from datetime import datetime, timezone

import pytest

from app.models.fleet import Assignment, Service, Vehicle
from app.models.incident import Incident
from app.schemas.incident import IncidentType, Priority
from scripts.demo import certificate, data, doorway, story
from tests.conftest import PASSWORD


@pytest.fixture
def demo(client, db_factory, add_user):
    # A user made by add_user has a hash of the usual password
    from app.models.user import User

    add_user("hash", "responder")

    with db_factory() as db:
        password_hash = db.query(User).one().hashed_password
        data.seed(db, datetime.now(timezone.utc), password_hash, password_hash)

    return story.Story(client, PASSWORD, PASSWORD)


def open_incidents(demo):
    return demo.send("GET", "/incidents/?active=true", data.OPERATOR).json()


def dispatch(demo, incident_id, call_sign):
    vehicles = demo.send("GET", "/vehicles/", data.OPERATOR).json()
    [vehicle] = [v["id"] for v in vehicles if v["call_sign"] == call_sign]
    response = demo.send("POST", "/assignments/", data.OPERATOR, {
        "incident_id": incident_id, "vehicle_ids": [vehicle]
    })
    assert response.status_code == 201, response.text


def test_demo_data_uses_real_choices():
    assert {c[0] for c in data.CALLOUTS} <= {kind.value for kind in IncidentType}
    assert {c[1] for c in data.CALLOUTS} <= {p.value for p in Priority}
    assert {u[0] for u in data.UNITS.values()} <= {s.value for s in Service}


def test_everything_is_visible_on_the_dashboard_map():
    places = [c[5] for c in data.CALLOUTS] + [u[3] for u in data.UNITS.values()]
    for latitude, longitude in places:
        assert -25.785 < latitude < -25.71 and 28.182 < longitude < 28.276


def test_demo_opens_with_history_and_one_callout_waiting(demo, db_factory):
    assert sorted(i["status"] for i in open_incidents(demo)) == [
        "En Route", "New", "On Scene"
    ]

    with db_factory() as db:
        assert db.query(Incident).filter(Incident.status == "Closed").count() > 100
        for unit in db.query(Assignment).filter(Assignment.cleared_at.is_not(None)):
            assert unit.assigned_at < unit.on_scene_at < unit.cleared_at
            assert unit.incident.created_at < unit.assigned_at


def test_guards_finish_a_callout_once_a_unit_is_sent(demo):
    [waiting] = [i for i in open_incidents(demo) if i["status"] == "New"]
    dispatch(demo, waiting["id"], "ALPHA-2")
    seen = set()

    for _ in range(80):
        demo.tick()
        seen.add(demo.send(
            "GET", f"/incidents/{waiting['id']}", data.OPERATOR
        ).json()["status"])

    assert seen == {"Assigned", "En Route", "On Scene", "Closed"}

    # New calls came in, but do not pile up while nobody dispatches
    waiting = [i for i in open_incidents(demo) if i["status"] == "New"]
    assert len(waiting) == story.MAX_WAITING


def test_the_presenters_guard_is_left_alone(demo, db_factory):
    [waiting] = [i for i in open_incidents(demo) if i["status"] == "New"]
    dispatch(demo, waiting["id"], data.GUARD_VEHICLE)

    for _ in range(10):
        demo.tick()

    mine = demo.send("GET", "/me/assignment", data.GUARD).json()["assignment"]
    assert mine["status"] == "Assigned"

    with db_factory() as db:
        [vehicle] = db.query(Vehicle).filter_by(call_sign=data.GUARD_VEHICLE)
        start = data.UNITS[data.GUARD_VEHICLE][3]
        assert (vehicle.latitude, vehicle.longitude) == start


def test_a_client_can_ask_for_help_in_the_demo(demo):
    answer = demo.send("POST", "/alerts/", data.CLIENT, {"kind": "panic"})
    assert answer.status_code == 204

    [alert] = [i for i in open_incidents(demo) if i["subscriber_name"]]
    dispatch(demo, alert["id"], "ALPHA-2")
    seen = set()

    for _ in range(60):
        demo.tick()
        mine = demo.send("GET", "/alerts/mine", data.CLIENT).json()["alert"]
        seen.add(mine and mine["status"])

    assert seen == {"Assigned", "En Route", "On Scene", None}


def test_a_vehicle_reaches_a_client_who_is_far_away(demo):
    # Cape Town, while the vehicles are in Pretoria
    here = {"latitude": -33.92, "longitude": 18.42, "accuracy": 10}
    demo.send("POST", "/alerts/", data.CLIENT, {"kind": "panic", "location": here})
    [alert] = [i for i in open_incidents(demo) if i["subscriber_name"]]
    assert alert["latitude"] == here["latitude"]

    dispatch(demo, alert["id"], "ALPHA-2")

    for _ in range(story.LONGEST_DRIVE + 6):
        demo.tick()

    mine = demo.send("GET", "/alerts/mine", data.CLIENT).json()["alert"]
    assert mine["status"] == "On Scene"


def test_a_guard_with_a_real_phone_is_not_moved(demo, db_factory):
    demo.tick()
    here = {"latitude": -25.70, "longitude": 28.20}
    demo.send("POST", "/tracker/location", data.GUARD, here)

    for _ in range(3):
        demo.tick()

    with db_factory() as db:
        [vehicle] = db.query(Vehicle).filter_by(call_sign=data.GUARD_VEHICLE)
        assert (vehicle.latitude, vehicle.longitude) == (-25.70, 28.20)


def test_certificate_is_private_and_kept(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    file = certificate.certificate_for("192.0.2.7")
    assert file.stat().st_mode & 0o777 == 0o600
    ssl.create_default_context(ssl.Purpose.CLIENT_AUTH).load_cert_chain(file)

    saved = file.read_bytes()
    assert certificate.certificate_for("192.0.2.7").read_bytes() == saved
    assert certificate.certificate_for("192.0.2.8").read_bytes() != saved

    file.write_text("damaged")
    assert certificate.certificate_for("192.0.2.7").read_bytes() != b"damaged"


def test_phones_reach_the_secure_page_with_either_address():
    async def scenario():
        async def secure_server(reader, writer):
            writer.write(b"secure:" + await reader.read(100))
            await writer.drain()
            writer.close()

        async def ask(message):
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(message)
            answer = await asyncio.wait_for(reader.read(1000), 5)
            writer.close()
            return answer

        inside = await asyncio.start_server(secure_server, "127.0.0.1", 0)
        visitors = []
        door = await doorway.open_doorway(
            0, inside.sockets[0].getsockname()[1], "https://demo", visitors.append
        )
        port = door.sockets[0].getsockname()[1]

        plain = await ask(b"GET /help/ HTTP/1.1\r\nHost: x\r\n\r\n")
        assert b" 307 " in plain and b"Location: https://demo/help/\r\n" in plain
        assert b"Location: https://demo/\r\n" in await ask(
            b"GET evil HTTP/1.1\r\n\r\n"
        )
        assert (await ask(b"\x16hello")).startswith(b"secure:\x16")
        assert await ask(b"\x00\r\n\r\n") == b""
        assert visitors == ["127.0.0.1"]

        inside.close()
        door.close()

    asyncio.run(scenario())
