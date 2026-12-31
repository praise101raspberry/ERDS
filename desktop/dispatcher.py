import os
import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QMainWindow,
    QWidget,
    QListWidget,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QStatusBar,
    QStackedWidget,
)

import theme
from login import LoginDialog
from pages.map import MapPage
from services.alarm import Alarm
from services.api_client import APIClient, APIError
from services.live_updates import LiveUpdates

from pages.dashboard import DashboardPage
from pages.incidents import IncidentsPage
from pages.dispatch import DispatchPage
from pages.responders import RespondersPage
from pages.subscribers import SubscribersPage
from pages.vehicles import VehiclesPage
from pages.reports import ReportsPage
from pages.settings import SettingsPage
from widgets.alarm_banner import AlarmBanner

# Live updates arrive at once. This is for when that connection is broken
CHECK_CRITICAL_MS = 15000


class DispatcherWindow(QMainWindow):
    def __init__(self, api, user):
        super().__init__()

        self.api = api
        self.logging_in = False
        self.logged_out = False
        self.api.on_session_expired = self.log_in_again
        self.alarm = Alarm()

        self.setWindowTitle(f"{theme.NAME} Dispatcher Console")
        self.resize(1500, 900)

        self.create_menu()
        self.setup_ui(user)
        self.create_status_bar()
        self.show_user(user)

        self.change_page("Dashboard")

        self.live = LiveUpdates(api, self)
        self.live.changed.connect(self.show_changes)
        self.live.moved.connect(self.map_page.move_vehicle)
        self.live.moved.connect(self.dashboard.move_vehicle)
        self.live.connection_changed.connect(self.show_connection)
        self.live.start()

        self.critical_timer = QTimer(self)
        self.critical_timer.timeout.connect(self.check_critical)
        self.critical_timer.start(CHECK_CRITICAL_MS)

    def closeEvent(self, event):
        self.critical_timer.stop()
        self.alarm.stop()
        self.live.stop()
        super().closeEvent(event)

    def create_menu(self):
        menu = self.menuBar()

        file_menu = menu.addMenu("File")
        file_menu.addAction("Log out", self.log_out)
        file_menu.addAction("Quit", self.close)

    def log_out(self):
        self.logged_out = True
        self.close()

    def setup_ui(self, user):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Navigation
        logo = QLabel()
        logo.setPixmap(theme.logo(44))
        brand = QLabel(theme.NAME)
        brand.setObjectName("brand")
        tagline = QLabel("Dispatcher Console")
        tagline.setObjectName("tagline")

        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(brand)
        names.addWidget(tagline)

        branding = QHBoxLayout()
        branding.setContentsMargins(16, 18, 16, 18)
        branding.setSpacing(10)
        branding.addWidget(logo)
        branding.addLayout(names, 1)

        self.navigation = QListWidget()
        self.navigation.setObjectName("navigation")

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)
        sidebar_layout.addLayout(branding)
        sidebar_layout.addWidget(self.navigation)

        self.navigation.addItems([
            "Dashboard",
            "Incidents",
            "Dispatch",
            "Map",
            "Responders",
            "Vehicles",
            "Subscribers",
            "Reports",
            "Settings",

        ])

        for row in range(self.navigation.count()):
            item = self.navigation.item(row)
            item.setIcon(theme.icon(item.text().lower(), theme.MUTED))

        self.navigation.setCurrentRow(0)
        self.navigation.currentTextChanged.connect(self.change_page)

        # Stacked Pages
        self.pages = QStackedWidget()
        self.pages.setContentsMargins(16, 12, 16, 12)

        self.dashboard = DashboardPage(self.api)
        self.dashboard.incident_chosen.connect(self.dispatch_incident)
        incidents = IncidentsPage(self.api)
        self.dispatch_page = DispatchPage(self.api)
        self.map_page = MapPage(self.api)
        responders = RespondersPage(self.api)
        vehicles = VehiclesPage(self.api)
        subscribers = SubscribersPage(self.api)
        reports = ReportsPage(self.api)
        self.settings_page = SettingsPage(self.api, user, self.alarm)

        self.pages.addWidget(self.dashboard)
        self.pages.addWidget(incidents)
        self.pages.addWidget(self.dispatch_page)
        self.pages.addWidget(self.map_page)
        self.pages.addWidget(responders)
        self.pages.addWidget(vehicles)
        self.pages.addWidget(subscribers)
        self.pages.addWidget(reports)
        self.pages.addWidget(self.settings_page)

        layout.addWidget(sidebar)

        self.banner = AlarmBanner(self.alarm)
        self.banner.chosen.connect(self.dispatch_incident)
        content = QVBoxLayout()
        content.setSpacing(0)
        content.addWidget(self.banner)
        content.addWidget(self.pages, 1)
        layout.addLayout(content, 1)

        central_widget.setLayout(layout)

    def change_page(self, page):
        pages = {
            "Dashboard": 0,
            "Incidents": 1,
            "Dispatch": 2,
            "Map": 3,
            "Responders": 4,
            "Vehicles": 5,
            "Subscribers": 6,
            "Reports": 7,
            "Settings": 8,
        }

        self.pages.setCurrentIndex(pages[page])
        self.statusBar().showMessage(f"Current Page: {page}")

        # Show current data, as other pages and dispatchers may have changed it
        current = self.pages.currentWidget()

        if hasattr(current, "refresh"):
            current.refresh()

        self.check_critical()

    def check_critical(self):
        """Look for critical incidents, whichever page is open."""

        # Without a login there is nothing to ask, and the login window is enough
        if not self.api.token:
            return

        try:
            self.banner.show_incidents(self.api.get_active_incidents())
        except APIError:
            # Keep warning about the last known ones. The status bar shows the rest
            pass

    def dispatch_incident(self, incident_id):
        """Open the Dispatch page with an incident already selected."""

        [item] = self.navigation.findItems("Dispatch", Qt.MatchFlag.MatchExactly)
        self.navigation.setCurrentItem(item)
        self.dispatch_page.choose(incident_id)

    def show_changes(self):
        """Reload the page being viewed. Others reload when they are opened."""

        # First, so that a slow page cannot delay the alarm
        self.check_critical()

        current = self.pages.currentWidget()

        if hasattr(current, "live_refresh"):
            current.live_refresh()
        elif hasattr(current, "refresh"):
            current.refresh()

    def show_connection(self, connected):
        self.live_label.setText(
            f'<span style="color:{theme.GREEN}">●</span> Live' if connected
            else f'<span style="color:{theme.RED}">●</span> Not live: reconnecting'
        )

    def create_status_bar(self):
        status = QStatusBar()

        self.live_label = QLabel("Connecting")
        status.addPermanentWidget(self.live_label)

        self.user_label = QLabel()
        status.addPermanentWidget(self.user_label)

        self.setStatusBar(status)

    def show_user(self, user):
        self.user_label.setText(f"{user['username']} ({user['role']})")
        self.settings_page.set_user(user)

    def log_in_again(self):
        """Ask for a new login when the current one has expired."""

        # A live update can arrive while the login window is already open
        if self.logging_in:
            return False

        self.logging_in = True

        dialog = LoginDialog(
            self.api,
            self,
            "Your session has expired. Please log in again."
        )

        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        self.logging_in = False

        if not accepted:
            return False

        self.show_user(dialog.user)

        return True


def main():
    app = QApplication(sys.argv)
    theme.apply(app)

    api = APIClient()
    login = LoginDialog(api)

    if login.exec() != QDialog.DialogCode.Accepted:
        return 0

    window = DispatcherWindow(api, login.user)
    window.show()
    result = app.exec()

    if window.logged_out:
        # Start again from the login screen. A new process, because Qt's web
        # engine can crash when its windows are created a second time.
        os.execv(sys.executable, [sys.executable, *sys.argv])

    return result


if __name__ == "__main__":
    sys.exit(main())