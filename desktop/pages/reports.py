import csv
from datetime import datetime, time, timedelta

from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import (
    QDateEdit,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QTabWidget,
)

import theme
from services.formatting import duration, local_date_time
from widgets.data_table import DataTable
from widgets.page import Page
from widgets.stat_card import StatCard

DEFAULT_DAYS = 30

PERFORMANCE_COLUMNS = [
    ("Incidents", lambda p: str(p["incidents"])),
    ("Average Time to Dispatch", lambda p: duration(p["average_dispatch"])),
    ("Average Response Time", lambda p: duration(p["average_response"])),
    ("90% Reached Within", lambda p: duration(p["response_90_percent"])),
]

EXPORT_COLUMNS = [
    ("Incident", lambda i: i["incident_number"]),
    ("Logged", lambda i: local_date_time(i["created_at"])),
    ("Type", lambda i: i["incident_type"]),
    ("Priority", lambda i: i["priority"]),
    ("Status", lambda i: i["status"]),
    ("Address", lambda i: i["address"]),
    ("Units", lambda i: ", ".join(i["vehicles"])),
    ("Seconds to dispatch", lambda i: i["dispatch_seconds"]),
    ("Seconds to arrival", lambda i: i["response_seconds"]),
]


def safe_cell(value):
    """Stop spreadsheets from running typed-in text as a formula."""

    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"

    return "" if value is None else value


def start_of_day(date):
    return datetime.combine(date, time.min).astimezone()


class ReportsPage(Page):

    def __init__(self, api):
        super().__init__(api, "Reports", "reports")

        self.incidents = []

        today = QDate.currentDate()
        self.start = self.date_input(today.addDays(1 - DEFAULT_DAYS))
        self.end = self.date_input(today)

        period = QHBoxLayout()
        period.addWidget(QLabel("Incidents logged from"))
        period.addWidget(self.start)
        period.addWidget(QLabel("to"))
        period.addWidget(self.end)
        self.add_button(period, "Show", self.refresh)
        period.addStretch()
        self.export_button = self.add_button(period, "Export CSV", self.export)
        self.export_button.setEnabled(False)

        self.incidents_card = StatCard("Incidents", "–", theme.BLUE)
        self.dispatch_card = StatCard("Average Time to Dispatch", "–", theme.ORANGE)
        self.response_card = StatCard("Average Response Time", "–", theme.GREEN)
        self.percent_card = StatCard("90% Reached Within", "–", theme.GREEN)

        cards = QHBoxLayout()

        for card in (
            self.incidents_card,
            self.dispatch_card,
            self.response_card,
            self.percent_card,
        ):
            cards.addWidget(card)

        name = lambda row: row["name"]

        self.by_priority = DataTable([("Priority", name), *PERFORMANCE_COLUMNS])
        self.by_type = DataTable([("Type", name), *PERFORMANCE_COLUMNS])
        self.by_vehicle = DataTable([
            ("Vehicle", name),
            ("Times Sent", lambda v: str(v["times_sent"])),
        ])
        self.by_incident = DataTable([
            ("Incident", lambda i: i["incident_number"]),
            ("Logged", lambda i: local_date_time(i["created_at"])),
            ("Type", lambda i: i["incident_type"]),
            ("Priority", lambda i: i["priority"]),
            ("Units", lambda i: ", ".join(i["vehicles"])),
            ("Time to Dispatch", lambda i: duration(i["dispatch_seconds"])),
            ("Response Time", lambda i: duration(i["response_seconds"])),
        ])

        tabs = QTabWidget()
        tabs.addTab(self.by_priority, "By Priority")
        tabs.addTab(self.by_type, "By Type")
        tabs.addTab(self.by_vehicle, "By Vehicle")
        tabs.addTab(self.by_incident, "Incidents")

        note = QLabel(
            "Times start when the call is logged. Response time ends when the "
            "first unit arrives. Incidents without a recorded time are left out "
            "of the averages."
        )
        note.setWordWrap(True)

        self.content.addLayout(period)
        self.content.addLayout(cards)
        self.content.addWidget(tabs, 1)
        self.content.addWidget(note)

    def date_input(self, date):
        date_input = QDateEdit(date)
        date_input.setCalendarPopup(True)
        date_input.setDisplayFormat("yyyy-MM-dd")

        return date_input

    def load(self):
        report = self.api.get_report(
            start_of_day(self.start.date().toPyDate()),
            # The last day is included, so the period ends as the next one starts
            start_of_day(self.end.date().toPyDate() + timedelta(days=1)),
        )

        total = report["total"]
        self.incidents_card.setValue(total["incidents"])
        self.dispatch_card.setValue(duration(total["average_dispatch"]))
        self.response_card.setValue(duration(total["average_response"]))
        self.percent_card.setValue(duration(total["response_90_percent"]))

        self.by_priority.show_records(report["by_priority"])
        self.by_type.show_records(report["by_type"])
        self.by_vehicle.show_records(report["by_vehicle"])
        self.by_incident.show_records(report["incidents"])

        self.incidents = report["incidents"]
        self.export_button.setEnabled(bool(self.incidents))

    def export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Incidents", "incidents.csv", "CSV files (*.csv)"
        )

        if not path:
            return

        try:
            self.write_csv(path)
        except OSError as error:
            self.show_error(f"Could not save the file: {error.strerror}")
        else:
            self.show_error("")

    def write_csv(self, path):
        # The BOM lets Excel recognise accented characters
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow([heading for heading, _ in EXPORT_COLUMNS])

            for incident in self.incidents:
                writer.writerow(
                    [safe_cell(value(incident)) for _, value in EXPORT_COLUMNS]
                )
