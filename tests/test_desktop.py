"""The desktop client against the real API, without a network or a screen."""

import pytest
import requests

from tests.conftest import PASSWORD
from tests.test_auth import INCIDENT

pytest.importorskip("PyQt6.QtWidgets", exc_type=ImportError)

# These need extra system libraries, which a server may not have
pytest.importorskip("PyQt6.QtWebEngineWidgets", exc_type=ImportError)

from PyQt6.QtTest import QSignalSpy
from PyQt6.QtWidgets import QApplication, QLineEdit

from dialogs.responder_dialog import ResponderDialog
from dialogs.vehicle_dialog import VehicleDialog
from login import LoginDialog
from pages.dispatch import DispatchPage
from pages.incidents import IncidentsPage
from pages.responders import RespondersPage
from pages.vehicles import VehiclesPage
from services.api_client import APIClient, APIError
from services.live_updates import LiveUpdates
from widgets.location_field import LocationField


@pytest.fixture(scope="session")
def qt():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def api(qt, client, monkeypatch):
    """An APIClient whose requests go to the test app."""

    api = APIClient()

    def send(method, url, json, headers, timeout):
        response = client.request(
            method, url.removeprefix(api.base_url), json=json, headers=headers
        )
        # httpx calls this is_success, requests calls it ok
        response.ok = response.is_success
        return response

    monkeypatch.setattr("services.api_client.requests.request", send)

    return api


def fail_to_connect(*args, **kwargs):
    raise requests.ConnectionError


def fill_in(dialog, username, password=PASSWORD):
    dialog.username.setText(username)
    dialog.password.setText(password)
    dialog.log_in()


def test_login_dialog(api, add_user):
    for role in ("dispatcher", "responder"):
        add_user(role, role)

    dialog = LoginDialog(api)

    fill_in(dialog, "dispatcher", "wrong")
    assert dialog.user is None
    assert dialog.message.text() == "Invalid username or password"

    fill_in(dialog, "responder")
    assert dialog.user is None
    assert api.token is None

    fill_in(dialog, "dispatcher")
    assert dialog.user["role"] == "dispatcher"
    assert dialog.result() == LoginDialog.DialogCode.Accepted


def test_incidents_page_survives_the_server_going_down(api, add_user, monkeypatch):
    add_user("dispatcher", "dispatcher")
    api.login("dispatcher", PASSWORD)
    api.create_incident(INCIDENT)

    page = IncidentsPage(api)
    assert page.table.rowCount() == 1
    assert page.error_label.isHidden()

    monkeypatch.setattr("services.api_client.requests.request", fail_to_connect)

    page.load_incidents()
    assert page.table.rowCount() == 1
    assert "Cannot reach" in page.error_label.text()
    assert not page.error_label.isHidden()

    # Opening the page while the server is down must not crash either
    assert IncidentsPage(api).table.rowCount() == 0


def test_expired_session_asks_for_login_and_retries(api, add_user):
    add_user("dispatcher", "dispatcher")
    api.token = "expired"

    api.on_session_expired = lambda: False
    with pytest.raises(APIError):
        api.get_incidents()

    # Cancelling once must not stop it from asking again
    api.on_session_expired = lambda: bool(api.login("dispatcher", PASSWORD))
    assert api.get_incidents() == []


def test_validation_errors_are_readable(api, add_user):
    add_user("dispatcher", "dispatcher")
    api.login("dispatcher", PASSWORD)

    with pytest.raises(APIError, match="^Address: String should have at least 1"):
        api.create_incident({**INCIDENT, "address": ""})


@pytest.fixture
def dispatcher(api, add_user):
    add_user("dispatcher", "dispatcher")
    api.login("dispatcher", PASSWORD)

    return api


def rows(table):
    return [
        [table.item(row, column).text() for column in range(table.columnCount())]
        for row in range(table.rowCount())
    ]


def test_dispatch_page(dispatcher):
    low = dispatcher.create_incident({**INCIDENT, "priority": "Low"})
    critical = dispatcher.create_incident({**INCIDENT, "priority": "Critical"})
    for call_sign in ("A", "B", "C"):
        dispatcher.create_vehicle({"call_sign": call_sign, "service": "EMS"})

    page = DispatchPage(dispatcher)
    page.refresh()
    assert [row[0] for row in rows(page.incidents)] == [
        critical["incident_number"], low["incident_number"]
    ]

    page.dispatch()
    assert "Select an incident" in page.error_label.text()

    page.incidents.selectRow(0)
    page.vehicles.selectRow(0)
    page.vehicles.selectRow(1)
    page.dispatch()

    assert page.error_label.isHidden()
    assert [row[0] for row in rows(page.vehicles)] == ["C"]
    assert [row[0] for row in rows(page.units)] == ["A", "B"]
    assert rows(page.incidents)[0][3] == "Assigned"

    page.units.selectRow(0)
    page.set_status("On Scene")
    assert rows(page.units)[0][2] == "On Scene"

    # The unit is still selected after the reload, and errors stay visible
    page.set_status("En Route")
    assert page.error_label.text() == "A is already On Scene"
    assert not page.error_label.isHidden()

    page.set_status("Cleared")
    assert [row[0] for row in rows(page.vehicles)] == ["A", "C"]


def test_vehicle_and_responder_pages(dispatcher):
    dialog = VehicleDialog(dispatcher.create_vehicle)
    dialog.submit()
    assert dialog.error_label.text().startswith("Call sign:")
    assert dialog.result() != dialog.DialogCode.Accepted

    dialog.call_sign.setText("AMB-1")
    dialog.service.setCurrentText("EMS")
    dialog.submit()
    assert dialog.result() == dialog.DialogCode.Accepted

    responders = RespondersPage(dispatcher)
    responders.refresh()

    dialog = ResponderDialog(dispatcher.create_responder, responders.vehicles)
    dialog.full_name.setText("Test Medic")
    dialog.vehicle.setCurrentIndex(1)
    dialog.submit()

    responders.refresh()
    assert rows(responders.table) == [["Test Medic", "", "Police", "AMB-1", "On duty"]]

    # Editing starts from the saved values
    saved = responders.table.record(0)
    dialog = ResponderDialog(None, responders.vehicles, saved)
    assert dialog.data() == {
        key: saved[key]
        for key in ("full_name", "phone", "service", "vehicle_id", "on_duty", "username")
    }

    vehicles = VehiclesPage(dispatcher)
    vehicles.refresh()
    assert rows(vehicles.table) == [["AMB-1", "EMS", "Available", "", "Test Medic"]]


def test_location_field(dispatcher):
    address = QLineEdit("1 Test Street")
    incident = {"latitude": -25.7, "longitude": 28.2}

    field = LocationField(dispatcher, address, incident)
    assert field.label.text() == "-25.70000, 28.20000"

    address.setText("2 Test Street")
    assert "Check the location" in field.label.text()

    field.set_position([-26.0, 28.0])
    assert field.label.text() == "-26.00000, 28.00000"
    assert field.data() == {"latitude": -26.0, "longitude": 28.0}

    assert LocationField(dispatcher, address).data() == {
        "latitude": None, "longitude": None
    }


def test_live_refresh_keeps_the_message_being_read(dispatcher, monkeypatch):
    page = VehiclesPage(dispatcher)

    page.show_error("A is already On Scene")
    page.live_refresh()
    assert page.error_label.text() == "A is already On Scene"

    page.refresh()
    assert page.error_label.text() == ""

    # A connection problem clears itself once reloading works again
    with monkeypatch.context() as patch:
        patch.setattr("services.api_client.requests.request", fail_to_connect)
        page.live_refresh()
        assert "Cannot reach" in page.error_label.text()

    page.live_refresh()
    assert page.error_label.text() == ""


def test_live_updates_group_changes_together(qt):
    live = LiveUpdates(APIClient())
    changes, moves = QSignalSpy(live.changed), QSignalSpy(live.moved)

    for _ in range(5):
        live.on_message('{"type": "changed"}')
    live.on_message('{"type": "moved", "vehicle": {"id": 1}}')

    assert changes.wait(2000)
    assert (len(changes), len(moves)) == (1, 1)
    assert moves[0] == [{"id": 1}]
