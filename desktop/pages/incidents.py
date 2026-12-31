from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QPushButton,
    QHBoxLayout,
    QLabel,
    QLineEdit
)

import theme
from dialogs.incident_details_dialog import IncidentDetailsDialog

from services.api_client import APIError
from services.formatting import kind
from services.urgency import open_first
from dialogs.new_incident_dialog import NewIncidentDialog
from widgets.data_table import DataTable
from widgets.stat_card import StatCard

class IncidentsPage(QWidget):

    def __init__(self, api):
        super().__init__()

        self.api = api

        layout = QVBoxLayout()
        layout.setSpacing(12)

        header = QHBoxLayout()

        picture = QLabel()
        picture.setPixmap(theme.picture("incidents", theme.ALARM, 26))
        header.addWidget(picture)
        title = QLabel("Incidents")
        title.setObjectName("title")

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search incidents...")

        new_btn = QPushButton("New Incident")
        theme.add_icon(new_btn, "add")
        self.search.addAction(
            theme.icon("search", theme.GREY), QLineEdit.ActionPosition.LeadingPosition
        )
        new_btn.setObjectName("primary")
        refresh_btn = QPushButton("Refresh")
        theme.add_icon(refresh_btn, "refresh")

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.search)
        header.addWidget(new_btn)
        header.addWidget(refresh_btn)

        layout.addLayout(header)

        self.error_label = QLabel()
        self.error_label.setObjectName("error")
        self.error_label.hide()

        layout.addWidget(self.error_label)

        stats_layout = QHBoxLayout()

        self.active_card = StatCard("Active", 0, theme.BLUE)
        self.critical_card = StatCard("Critical", 0, theme.RED)
        self.new_card = StatCard("New", 0, theme.ORANGE)
        self.total_card = StatCard("Total", 0, theme.GREY)

        stats_layout.addWidget(self.active_card)
        stats_layout.addWidget(self.critical_card)
        stats_layout.addWidget(self.new_card)
        stats_layout.addWidget(self.total_card)

        layout.addLayout(stats_layout)

        self.table = DataTable([
            ("Incident No", lambda i: i["incident_number"]),
            ("Type", kind),
            ("Priority", lambda i: i["priority"]),
            ("Status", lambda i: i["status"] or ""),
            ("Caller", lambda i: i["caller_name"]),
            ("Phone", lambda i: i["caller_phone"] or ""),
        ])

        layout.addWidget(self.table, 1)

        self.setLayout(layout)

        refresh_btn.clicked.connect(self.load_incidents)
        self.table.cellDoubleClicked.connect(self.open_incident)
        new_btn.clicked.connect(self.new_incident)
        self.search.textChanged.connect(self.filter_table)

        self.load_incidents()

    def open_incident(self, row, column):

        incident = self.table.record(row)

        dialog = IncidentDetailsDialog(self.api, incident, self)

        if dialog.exec():
            self.load_incidents()

    def new_incident(self):

        dialog = NewIncidentDialog(self.api, self)

        if dialog.exec():
            self.load_incidents()

    def refresh(self):
        self.load_incidents()

    def load_incidents(self):
        try:
            incidents = self.api.get_incidents()
        except APIError as error:
            # Keep showing the last known incidents
            self.error_label.setText(f"Could not refresh incidents: {error}")
            self.error_label.show()
            return

        self.error_label.hide()
        self.table.show_records(sorted(incidents, key=open_first))

        # Calculate statistics
        active = 0
        critical = 0
        new = 0

        for incident in incidents:

            if incident["status"] != "Closed":
                active += 1

                # Open ones only, as on the Dashboard
                if incident["priority"] == "Critical":
                    critical += 1

            if incident["status"] == "New":
                new += 1

        # Update cards
        self.active_card.setValue(active)
        self.critical_card.setValue(critical)
        self.critical_card.setAlert(critical > 0)
        self.new_card.setValue(new)
        self.total_card.setValue(len(incidents))

        # Rows may have changed, so apply the current search again
        self.filter_table(self.search.text())

    def filter_table(self, text):

        text = text.lower()

        for row in range(self.table.rowCount()):

            show = False

            for column in range(self.table.columnCount()):

                item = self.table.item(row, column)

                if item and text in item.text().lower():
                    show = True
                    break

            self.table.setRowHidden(row, not show)
