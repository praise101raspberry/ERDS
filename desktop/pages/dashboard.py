from PyQt6.QtWidgets import QGridLayout

import theme
from widgets.page import Page
from widgets.stat_card import StatCard

CARDS = [
    ("open_incidents", "🚨 Open Incidents", theme.BLUE),
    ("critical_incidents", "🔥 Critical Incidents", theme.RED),
    ("awaiting_dispatch", "⏳ Waiting for a Unit", theme.ORANGE),
    ("active_units", "🚓 Units Dispatched", theme.BLUE),
    ("available_vehicles", "🚑 Available Vehicles", theme.GREEN),
    ("responders_on_duty", "👮 Responders on Duty", theme.GREEN),
]


class DashboardPage(Page):

    def __init__(self, api):
        super().__init__(api, "📋 Dashboard")

        self.cards = {}
        grid = QGridLayout()
        grid.setSpacing(20)

        for index, (key, title, color) in enumerate(CARDS):
            self.cards[key] = StatCard(title, "–", color)
            self.cards[key].setFixedHeight(180)
            grid.addWidget(self.cards[key], index // 3, index % 3)

        self.content.addLayout(grid)
        self.content.addStretch()

    def load(self):
        numbers = self.api.get_dashboard()

        for key, card in self.cards.items():
            card.setValue(numbers[key])

        self.cards["critical_incidents"].setAlert(numbers["critical_incidents"] > 0)
