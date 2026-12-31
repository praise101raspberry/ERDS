"""The desktop client against the real API, without a network or a screen."""

import pytest
import requests

from tests.conftest import PASSWORD
from tests.test_auth import INCIDENT

pytest.importorskip("PyQt6.QtWidgets", exc_type=ImportError)

from PyQt6.QtWidgets import QApplication

from login import LoginDialog
from pages.incidents import IncidentsPage
from services.api_client import APIClient, APIError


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
