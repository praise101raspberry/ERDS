from PyQt6.QtCore import QDateTime, QTimer, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

import theme
from services.formatting import kind
from services.urgency import urgency
from widgets.data_table import DataTable
from widgets.map_view import MapView, move_vehicle, show_live_map
from widgets.page import Page
from widgets.stat_card import StatCard

CARDS = [
    ("critical_incidents", "Critical", theme.RED, "incidents"),
    ("open_incidents", "Open", theme.BLUE, "dashboard"),
    ("awaiting_dispatch", "Waiting", theme.ORANGE, "waiting"),
    ("active_units", "Dispatched", theme.BLUE, "dispatch"),
    ("available_vehicles", "Available", theme.GREEN, "vehicles"),
    ("responders_on_duty", "On duty", theme.GREEN, "responders"),
]


class DashboardPage(Page):

    # The id of an incident that was double-clicked
    incident_chosen = pyqtSignal(int)

    def __init__(self, api):
        super().__init__(api, "Dashboard", "dashboard")

        self.clock = QLabel()
        self.clock.setObjectName("clock")
        self.header.insertWidget(self.header.count() - 1, self.clock)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.show_time)
        self.timer.start(1000)
        self.show_time()

        self.cards = {}
        cards = QHBoxLayout()
        cards.setSpacing(12)

        for key, title, color, icon in CARDS:
            self.cards[key] = StatCard(title, "–", color, icon)
            cards.addWidget(self.cards[key], 1)

        self.incidents = DataTable([
            ("Priority", lambda i: i["priority"]),
            ("Type", kind),
            ("Address", lambda i: i["address"]),
            ("Status", lambda i: i["status"] or ""),
        ])

        self.incidents.setToolTip("Double-click an incident to dispatch units")
        self.incidents.cellDoubleClicked.connect(
            lambda row, column: self.incident_chosen.emit(
                self.incidents.record(row)["id"]
            )
        )

        self.map = MapView("index.html")
        self.map.ready.connect(self.refresh)

        lower = QHBoxLayout()
        lower.setSpacing(16)
        lower.addLayout(self.section("Most urgent incidents", self.incidents), 1)
        lower.addLayout(self.section("Live map", self.map), 1)

        self.content.addLayout(cards)
        self.content.addLayout(lower, 1)

    def section(self, title, widget):
        label = QLabel(title)
        label.setObjectName("section")
        layout = QVBoxLayout()
        layout.setSpacing(8)
        layout.addWidget(label)
        layout.addWidget(widget, 1)

        return layout

    def show_time(self):
        now = QDateTime.currentDateTime()
        self.clock.setText(now.toString("ddd d MMM   HH:mm:ss"))

    def load(self):
        numbers = self.api.get_dashboard()
        incidents = self.api.get_active_incidents()

        for key, card in self.cards.items():
            card.setValue(numbers[key])

        self.cards["critical_incidents"].setAlert(numbers["critical_incidents"] > 0)
        self.incidents.show_records(sorted(incidents, key=urgency))

        if self.map.is_ready:
            show_live_map(self.map, self.api)

    def move_vehicle(self, vehicle):
        move_vehicle(self.map, vehicle)
