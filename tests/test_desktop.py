"""The desktop client against the real API, without a network or a screen."""

import csv
import re

import pytest
import requests

from app.models.fleet import Service
from app.schemas.incident import IncidentType, Priority, Status
from tests.conftest import PASSWORD
from tests.test_auth import INCIDENT

pytest.importorskip("PyQt6.QtWidgets", exc_type=ImportError)

# These need extra system libraries, which a server may not have
pytest.importorskip("PyQt6.QtWebEngineWidgets", exc_type=ImportError)

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtTest import QSignalSpy
from PyQt6.QtWidgets import QApplication, QLineEdit, QWidget

from dialogs.account_dialogs import ChangePasswordDialog, NewAccountDialog, RoleDialog
from dialogs.responder_dialog import ResponderDialog
from dialogs.new_incident_dialog import NewIncidentDialog
from dialogs.subscriber_dialog import SubscriberDialog
from dialogs.vehicle_dialog import SERVICES, VehicleDialog
import dispatcher as console
import theme
from login import LoginDialog
from pages.dashboard import DashboardPage
from pages.dispatch import DispatchPage
from pages.incidents import IncidentsPage
from pages.map import MapPage
from pages.reports import ReportsPage
from pages.responders import RespondersPage
from pages.settings import SettingsPage
from pages.subscribers import SubscribersPage
from pages.vehicles import VehiclesPage
from services.alarm import SOUND, Alarm
from services.api_client import APIClient, APIError
from services.formatting import duration
from services.live_updates import LiveUpdates
from services.preferences import server_address
from widgets.location_field import LocationField


@pytest.fixture(scope="session")
def qt():
    yield QApplication.instance() or QApplication([])


class FakeMapView(QWidget):
    """Stands in for the browser that draws the map, and records its calls."""

    ready = pyqtSignal()
    is_ready = True

    def __init__(self, page):
        super().__init__()
        self.calls = []

    def call(self, *arguments):
        self.calls.append(arguments)


@pytest.fixture(autouse=True)
def fake_maps(monkeypatch):
    for page in ("dashboard", "map"):
        monkeypatch.setattr(f"pages.{page}.MapView", FakeMapView)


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
    assert server_address() == dialog.server.text()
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


def test_incidents_page_counts_only_open_critical_incidents(dispatcher):
    critical = {**INCIDENT, "priority": "Critical"}
    dispatcher.create_incident(critical)
    closed = dispatcher.create_incident(critical)
    dispatcher.update_incident(closed["id"], {**critical, "status": "Closed"})

    page = IncidentsPage(dispatcher)
    dashboard = DashboardPage(dispatcher)
    dashboard.refresh()

    assert page.critical_card.value.text() == "1"
    assert page.critical_card.property("alert")
    assert dashboard.cards["critical_incidents"].value.text() == "1"
    assert page.total_card.value.text() == "2"

    # The alert ends with the last critical incident
    dispatcher.update_incident(page.table.record(0)["id"], {**critical, "status": "Closed"})
    page.refresh()
    dashboard.refresh()
    assert not page.critical_card.property("alert")
    assert not dashboard.cards["critical_incidents"].property("alert")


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


def test_dispatch_and_map_pages_leave_out_closed_incidents(dispatcher):
    still_open = dispatcher.create_incident(INCIDENT)
    closed = dispatcher.create_incident(INCIDENT)
    dispatcher.update_incident(closed["id"], {**INCIDENT, "status": "Closed"})

    page = DispatchPage(dispatcher)
    page.refresh()
    assert [row[0] for row in rows(page.incidents)] == [still_open["incident_number"]]

    page = MapPage(dispatcher)
    page.refresh()
    assert page.error_label.text() == ""
    assert still_open["incident_number"] in page.missing_label.text()
    assert closed["incident_number"] not in page.missing_label.text()


def test_vehicle_and_responder_pages(dispatcher, add_user):
    add_user("medic", "responder")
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

    dialog = ResponderDialog(
        dispatcher.create_responder, responders.vehicles, responders.logins
    )
    dialog.full_name.setText("Test Medic")
    dialog.vehicle.setCurrentIndex(1)
    dialog.username.setCurrentText("medic")
    dialog.submit()

    responders.refresh()
    assert rows(responders.table) == [
        ["Test Medic", "", "Police", "AMB-1", "medic", "On duty"]
    ]

    # Editing starts from the saved values
    saved = responders.table.record(0)
    dialog = ResponderDialog(None, responders.vehicles, responders.logins, saved)
    assert dialog.data() == {
        key: saved[key]
        for key in ("full_name", "phone", "service", "vehicle_id", "on_duty", "username")
    }

    vehicles = VehiclesPage(dispatcher)
    vehicles.refresh()
    assert rows(vehicles.table) == [["AMB-1", "EMS", "Available", "", "Test Medic"]]


def test_subscribers_page_and_their_alerts(dispatcher, add_user, client, token_for):
    add_user("client", "subscriber")
    page = SubscribersPage(dispatcher)
    page.refresh()

    dialog = SubscriberDialog(dispatcher, dispatcher.create_subscriber, page.logins)
    dialog.full_name.setText("Test Client")
    dialog.phone.setText("000")
    dialog.address.setText("1 Test Street")
    dialog.location.set_position([-25.7, 28.2])
    dialog.username.setCurrentText("client")
    dialog.submit()
    assert dialog.error_label.text() == ""

    page.refresh()
    assert rows(page.table) == [
        ["Test Client", "000", "1 Test Street", "client", "Active"]
    ]

    # Editing starts from the saved values
    saved = page.table.record(0)
    dialog = SubscriberDialog(dispatcher, None, page.logins, saved)
    assert dialog.data() == {key: saved[key] for key in dialog.data()}

    # An alert is easy to recognise, and so is a cancelled one
    headers = {"Authorization": f"Bearer {token_for('client')}"}
    client.post("/alerts/", json={"kind": "panic"}, headers=headers)
    incidents = IncidentsPage(dispatcher)
    assert rows(incidents.table)[0][1] == "Panic Button (app)"

    client.put("/alerts/cancel", headers=headers)
    incidents.refresh()
    assert rows(incidents.table)[0][1] == "Panic Button (cancelled in app)"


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


def test_login_checks_the_server_address(api):
    dialog = LoginDialog(api)
    dialog.server.setText("erds.example.com")
    dialog.log_in()
    assert "must start with http" in dialog.message.text()

    dialog.server.setText("https://erds.example.com/ ")
    assert dialog.use_server()
    assert api.base_url == "https://erds.example.com"


def test_dashboard_page(dispatcher):
    dispatcher.create_incident(INCIDENT)

    page = DashboardPage(dispatcher)
    page.refresh()
    assert page.cards["open_incidents"].value.text() == "1"
    assert page.cards["available_vehicles"].value.text() == "0"


def test_reports_page_and_export(dispatcher, tmp_path):
    vehicle = dispatcher.create_vehicle({"call_sign": "A", "service": "EMS"})
    incident = dispatcher.create_incident({**INCIDENT, "address": "=1+1"})
    [unit] = dispatcher.dispatch(incident["id"], [vehicle["id"]])
    dispatcher.set_assignment_status(unit["id"], "On Scene")

    page = ReportsPage(dispatcher)
    assert not page.export_button.isEnabled()

    page.refresh()
    assert page.error_label.text() == ""
    assert page.incidents_card.value.text() == "1"
    assert rows(page.by_priority)[0][:2] == ["High", "1"]
    assert rows(page.by_vehicle) == [["A", "1"]]

    page.write_csv(tmp_path / "report.csv")
    with open(tmp_path / "report.csv", encoding="utf-8-sig", newline="") as file:
        [row] = csv.DictReader(file)

    assert row["Incident"] == incident["incident_number"]
    assert row["Address"] == "'=1+1"
    assert row["Units"] == "A"
    assert int(row["Seconds to arrival"]) < 60

    # A period that ends before it starts is explained
    page.end.setDate(page.start.date().addDays(-5))
    page.refresh()
    assert "start date must be before" in page.error_label.text()


def test_every_priority_and_status_has_a_colour():
    assert set(theme.PRIORITIES) == {priority.value for priority in Priority}

    vehicle_only = {"Available", "Out of Service"}
    duty = {"On duty", "Off duty", "Active", "Suspended"}
    assert set(theme.STATUSES) == {s.value for s in Status} | vehicle_only | duty


def test_dashboard_opens_an_incident_for_dispatch(dispatcher, monkeypatch):
    # Tests must never connect to a real server
    monkeypatch.setattr(LiveUpdates, "start", lambda self: None)

    low = dispatcher.create_incident({**INCIDENT, "priority": "Low"})
    critical = dispatcher.create_incident({**INCIDENT, "priority": "Critical"})
    window = console.DispatcherWindow(
        dispatcher, {"username": "dispatcher", "role": "dispatcher"}
    )

    table = window.dashboard.incidents
    assert [table.record(row)["id"] for row in range(2)] == [critical["id"], low["id"]]

    table.cellDoubleClicked.emit(1, 0)
    assert window.pages.currentWidget() is window.dispatch_page
    assert window.navigation.currentItem().text() == "Dispatch"
    assert [i["id"] for i in window.dispatch_page.incidents.selected()] == [low["id"]]

    # Both maps follow a vehicle that moves
    window.live.moved.emit({"id": 1})
    for page in (window.dashboard, window.map_page):
        assert page.map.calls[-1] == ("updateVehicle", {"id": 1})


class FakeAlarm:
    is_on = False

    def can_be_heard(self):
        return True

    def start(self):
        self.is_on = True

    def stop(self):
        self.is_on = False

    def test(self):
        pass


def test_alarm_until_somebody_responds(dispatcher, monkeypatch):
    monkeypatch.setattr(LiveUpdates, "start", lambda self: None)
    monkeypatch.setattr(console, "Alarm", FakeAlarm)
    window = console.DispatcherWindow(
        dispatcher, {"username": "dispatcher", "role": "dispatcher"}
    )
    banner, alarm = window.banner, window.alarm
    critical = {**INCIDENT, "priority": "Critical"}

    dispatcher.create_incident(INCIDENT)
    window.show_changes()
    assert banner.isHidden() and not alarm.is_on

    # On a page that does not show incidents
    window.navigation.setCurrentRow(4)
    first = dispatcher.create_incident({**critical, "address": "<b>1</b> Street"})
    window.show_changes()
    assert not banner.isHidden() and alarm.is_on
    assert "Fire: <b>1</b> Street" in banner.label.text()

    # Silence is only for what is already known, and the banner stays
    banner.silence_button.click()
    window.check_critical()
    assert not alarm.is_on and not banner.isHidden()
    second = dispatcher.create_incident(critical)
    window.check_critical()
    assert alarm.is_on
    assert "2 critical incidents" in banner.label.text()

    # The one that has waited longest is ready to be dispatched
    banner.dispatch_button.click()
    assert not alarm.is_on
    assert window.pages.currentWidget() is window.dispatch_page
    assert [i["id"] for i in window.dispatch_page.incidents.selected()] == [first["id"]]

    for number, incident in enumerate((first, second)):
        vehicle = dispatcher.create_vehicle({"call_sign": f"A{number}", "service": "Fire"})
        dispatcher.dispatch(incident["id"], [vehicle["id"]])
    window.check_critical()
    assert banner.isHidden()

    # A problem with the server does not hide a warning
    dispatcher.create_incident(critical)
    window.check_critical()
    monkeypatch.setattr("services.api_client.requests.request", fail_to_connect)
    window.check_critical()
    assert not banner.isHidden() and alarm.is_on

    window.close()
    assert not alarm.is_on


def test_real_alarm_starts_and_stops(qt):
    alarm = Alarm()
    alarm.start()
    assert alarm.is_on
    alarm.stop()
    assert not alarm.is_on
    assert SOUND.stat().st_size > 10_000


def test_incidents_page_shows_open_and_urgent_ones_first(dispatcher):
    ids = {}
    for name, priority in (("old", "Critical"), ("low", "Low"),
                           ("high", "High"), ("new", "Low")):
        ids[name] = dispatcher.create_incident({**INCIDENT, "priority": priority})["id"]
    for name in ("old", "new"):
        dispatcher.update_incident(ids[name], {**INCIDENT, "status": "Closed"})

    page = IncidentsPage(dispatcher)
    table = page.table
    assert [table.record(row)["id"] for row in range(4)] == [
        ids["high"], ids["low"], ids["new"], ids["old"]
    ]


def test_every_icon_can_be_drawn(qt):
    for file in (theme.LOGO.parent / "icons").glob("*.svg"):
        image = theme.picture(file.stem, "white").toImage()
        assert any(
            image.pixelColor(x, y).alpha()
            for x in range(image.width()) for y in range(image.height())
        ), file.name


def test_forms_offer_every_service_and_incident_type(api):
    dialog = NewIncidentDialog(api)
    form = dialog.incident_type
    assert [form.itemText(i) for i in range(form.count() - 1)] == [
        kind.value for kind in IncidentType if kind != IncidentType.OTHER
    ]
    assert SERVICES == [service.value for service in Service]


def test_map_markers_have_icons():
    page = (theme.LOGO.parents[1] / "maps" / "index.html").read_text()
    names = re.findall(r'": "([a-z-]+)"|\|\| "([a-z-]+)"', page)
    assert len(names) == 14
    for pair in names:
        assert (theme.LOGO.parent / "icons" / f"{''.join(pair)}.svg").exists(), pair


def test_logo_can_be_drawn(qt):
    assert theme.logo(96).toImage().pixelColor(48, 48).alpha() > 0


def test_themed_pages_can_be_drawn(qt, dispatcher):
    dispatcher.create_incident({**INCIDENT, "priority": "Critical"})
    dispatcher.create_vehicle({"call_sign": "A", "service": "EMS"})

    try:
        theme.apply(qt)

        for page in (IncidentsPage(dispatcher), VehiclesPage(dispatcher)):
            page.resize(1000, 600)
            page.refresh()
            assert not page.grab().isNull()
    finally:
        qt.setStyleSheet("")


def test_durations():
    assert [duration(s) for s in (None, 5, 125, 3900)] == [
        "–", "0 min 05 s", "2 min 05 s", "1 h 05 min"
    ]


def test_settings_page(api, add_user):
    add_user("admin", "admin")
    admin = api.login("admin", PASSWORD)

    page = SettingsPage(api, admin)
    page.refresh()
    assert [row[0] for row in rows(page.table)] == ["admin"]

    dialog = NewAccountDialog(api.create_user)
    dialog.username.setText("new")
    dialog.email.setText("new@example.com")
    dialog.password.setText("first-password")
    dialog.repeat.setText("different")
    dialog.submit()
    assert dialog.error_label.text() == "The passwords do not match."

    dialog.repeat.setText("first-password")
    dialog.submit()
    page.refresh()
    assert rows(page.table)[1] == ["new", "new@example.com", "responder"]

    user = page.table.record(1)
    dialog = RoleDialog(lambda data: api.change_role(user["id"], data), user)
    dialog.role.setCurrentText("dispatcher")
    dialog.submit()
    page.refresh()
    assert rows(page.table)[1][2] == "dispatcher"

    api.reset_password(user["id"], {"password": "second-password"})
    new = api.login("new", "second-password")

    dialog = ChangePasswordDialog(api.change_password)
    dialog.current.setText("wrong")
    dialog.password.setText("third-password")
    dialog.repeat.setText("third-password")
    dialog.submit()
    assert dialog.error_label.text() == "The current password is not correct"

    dialog.current.setText("second-password")
    dialog.submit()
    # Still logged in, without being asked for the new password
    assert api.get_incidents() == []
    api.login("new", "third-password")

    # Someone who is not an admin does not see the accounts
    page.set_user(new)
    assert page.accounts.isHidden()
    page.refresh()
    assert page.error_label.text() == ""
