"""Settings kept on this computer."""

from PyQt6.QtCore import QSettings

from services.api_client import BASE_URL


def _settings():
    return QSettings("ERDS", "Dispatcher Console")


def server_address():
    return _settings().value("server_address", BASE_URL)


def save_server_address(address):
    _settings().setValue("server_address", address)
