from datetime import datetime

from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from widgets.data_table import DataTable
from widgets.page import Page

PRIORITIES = ["Critical", "High", "Medium", "Low"]


def urgency(incident):
    """Most urgent first, then longest waiting."""

    priority = incident["priority"]
    # An unknown priority goes to the top, where it will be noticed
    rank = PRIORITIES.index(priority) if priority in PRIORITIES else -1

    return rank, incident["id"]


def local_time(timestamp):
    if timestamp is None:
        return ""

    return datetime.fromisoformat(timestamp).astimezone().strftime("%H:%M:%S")


class DispatchPage(Page):

    def __init__(self, api):
        super().__init__(api, "🚑 Dispatch")

        self.incidents = DataTable([
            ("Incident", lambda i: i["incident_number"]),
            ("Type", lambda i: i["incident_type"]),
            ("Priority", lambda i: i["priority"]),
            ("Status", lambda i: i["status"]),
            ("Address", lambda i: i["address"]),
        ])

        self.vehicles = DataTable([
            ("Call Sign", lambda v: v["call_sign"]),
            ("Service", lambda v: v["service"]),
            ("Crew on Duty", lambda v: ", ".join(v["crew"]) or "No crew"),
        ], multi_select=True)

        self.units = DataTable([
            ("Unit", lambda a: a["vehicle_call_sign"]),
            ("Incident", lambda a: a["incident_number"]),
            ("Status", lambda a: a["status"]),
            ("Assigned", lambda a: local_time(a["assigned_at"])),
            ("En Route", lambda a: local_time(a["en_route_at"])),
            ("On Scene", lambda a: local_time(a["on_scene_at"])),
        ])

        top = QHBoxLayout()
        top.addLayout(self.section("1. Choose an open incident", self.incidents), 3)
        top.addLayout(self.section("2. Choose available units", self.vehicles), 2)
        self.content.addLayout(top, 3)

        self.add_button(self.content, "🚨 Dispatch selected units", self.dispatch)

        self.content.addLayout(self.section("Active units", self.units), 2)

        buttons = QHBoxLayout()
        buttons.addWidget(QLabel("Set selected unit to:"))

        for status in ("En Route", "On Scene", "Cleared"):
            self.add_button(
                buttons, status, lambda status=status: self.set_status(status)
            )

        buttons.addStretch()
        self.content.addLayout(buttons)

    def section(self, title, table):
        layout = QVBoxLayout()
        layout.addWidget(QLabel(title))
        layout.addWidget(table)

        return layout

    def load(self):
        # Fetch everything first, so a failure cannot leave a half-updated page
        incidents = self.api.get_incidents()
        vehicles = self.api.get_vehicles()
        units = self.api.get_active_assignments()

        self.incidents.show_records(sorted(
            (i for i in incidents if i["status"] != "Closed"), key=urgency
        ))
        self.vehicles.show_records(
            [v for v in vehicles if v["status"] == "Available"]
        )
        self.units.show_records(units)

    def dispatch(self):
        incidents = self.incidents.selected()
        vehicles = self.vehicles.selected()

        if not incidents or not vehicles:
            self.show_error("Select an incident and at least one available unit.")
            return

        self.perform(lambda: self.api.dispatch(
            incidents[0]["id"], [vehicle["id"] for vehicle in vehicles]
        ))

    def set_status(self, status):
        units = self.units.selected()

        if not units:
            self.show_error("Select an active unit first.")
            return

        self.perform(lambda: self.api.set_assignment_status(units[0]["id"], status))
