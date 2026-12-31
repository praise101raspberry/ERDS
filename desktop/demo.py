"""The dispatcher console, logged in to the demo. Started by scripts.demo."""

import sys

from PyQt6.QtWidgets import QApplication, QLabel

import theme
from dispatcher import DispatcherWindow
from services.api_client import APIClient


def main():
    address, username, password = sys.argv[1:4]

    app = QApplication(sys.argv[:1])
    theme.apply(app)

    # Skips the login window, which would remember the address of the demo
    api = APIClient()
    api.base_url = address
    window = DispatcherWindow(api, api.login(username, password))

    # Nobody knows this password, so log in again by itself when a login expires
    api.on_session_expired = lambda: bool(api.login(username, password))

    # So that nobody mistakes it for the real thing
    window.setWindowTitle(f"{theme.NAME} demo: all data is made up")
    window.statusBar().insertPermanentWidget(0, QLabel("DEMO: all data is made up"))
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
