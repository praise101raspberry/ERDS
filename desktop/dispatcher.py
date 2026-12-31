import sys

from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QMainWindow,
    QWidget,
    QListWidget,
    QLabel,
    QHBoxLayout,
    QStatusBar,
    QStackedWidget,
)

from login import LoginDialog
from pages.map import MapPage
from services.api_client import APIClient

from pages.dashboard import DashboardPage
from pages.incidents import IncidentsPage
from pages.dispatch import DispatchPage
from pages.responders import RespondersPage
from pages.vehicles import VehiclesPage
from pages.reports import ReportsPage
from pages.settings import SettingsPage


class DispatcherWindow(QMainWindow):
    def __init__(self, api, user):
        super().__init__()

        self.api = api
        self.api.on_session_expired = self.log_in_again

        self.setWindowTitle("ERDS Dispatcher Console")
        self.resize(1500, 900)

        self.create_menu()
        self.setup_ui()
        self.create_status_bar()
        self.show_user(user)

    def create_menu(self):
        menu = self.menuBar()

        menu.addMenu("File")
        menu.addMenu("View")
        menu.addMenu("Help")

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QHBoxLayout()

        # Navigation
        self.navigation = QListWidget()
        self.navigation.setFixedWidth(220)

        self.navigation.addItems([
            "Dashboard",
            "Incidents",
            "Dispatch",
            "Map",
            "Responders",
            "Vehicles",
            "Reports",
            "Settings",

        ])

        self.navigation.setCurrentRow(0)
        self.navigation.currentTextChanged.connect(self.change_page)

        # Stacked Pages
        self.pages = QStackedWidget()

        dashboard = DashboardPage()
        incidents = IncidentsPage(self.api)
        dispatch = DispatchPage(self.api)
        map_page = MapPage(self.api)
        responders = RespondersPage(self.api)
        vehicles = VehiclesPage(self.api)
        reports = ReportsPage()
        settings = SettingsPage()

        self.pages.addWidget(dashboard)
        self.pages.addWidget(incidents)
        self.pages.addWidget(dispatch)
        self.pages.addWidget(map_page)
        self.pages.addWidget(responders)
        self.pages.addWidget(vehicles)
        self.pages.addWidget(reports)
        self.pages.addWidget(settings)

        layout.addWidget(self.navigation, 1)
        layout.addWidget(self.pages, 5)

        central_widget.setLayout(layout)

    def change_page(self, page):
        pages = {
            "Dashboard": 0,
            "Incidents": 1,
            "Dispatch": 2,
            "Map": 3,
            "Responders": 4,
            "Vehicles": 5,
            "Reports": 6,
            "Settings": 7,
        }

        self.pages.setCurrentIndex(pages[page])
        self.statusBar().showMessage(f"Current Page: {page}")

        # Show current data, as other pages and dispatchers may have changed it
        current = self.pages.currentWidget()

        if hasattr(current, "refresh"):
            current.refresh()

    def create_status_bar(self):
        status = QStatusBar()

        self.user_label = QLabel()
        status.addPermanentWidget(self.user_label)

        self.setStatusBar(status)

    def show_user(self, user):
        self.user_label.setText(f"👤 {user['username']} ({user['role']})")

    def log_in_again(self):
        """Ask for a new login when the current one has expired."""

        dialog = LoginDialog(
            self.api,
            self,
            "Your session has expired. Please log in again."
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False

        self.show_user(dialog.user)

        return True


def main():
    app = QApplication(sys.argv)

    api = APIClient()
    login = LoginDialog(api)

    if login.exec() != QDialog.DialogCode.Accepted:
        return 0

    window = DispatcherWindow(api, login.user)
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())