from PyQt6.QtWidgets import QGridLayout

from widgets.page import Page
from widgets.stat_card import StatCard

CARDS = [
    ("open_incidents", "🚨 Open Incidents", "#2980B9"),
    ("critical_incidents", "🔥 Critical Incidents", "#C0392B"),
    ("awaiting_dispatch", "⏳ Waiting for a Unit", "#E67E22"),
    ("active_units", "🚓 Units Dispatched", "#2980B9"),
    ("available_vehicles", "🚑 Available Vehicles", "#27AE60"),
    ("responders_on_duty", "👮 Responders on Duty", "#27AE60"),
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
