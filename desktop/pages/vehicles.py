from dialogs.vehicle_dialog import VehicleDialog
from widgets.data_table import DataTable
from widgets.page import Page


class VehiclesPage(Page):

    def __init__(self, api):
        super().__init__(api, "Vehicles", "vehicles")

        button = self.add_button(self.header, "New Vehicle", self.new_vehicle, "add")
        button.setObjectName("primary")

        self.table = DataTable([
            ("Call Sign", lambda v: v["call_sign"]),
            ("Service", lambda v: v["service"]),
            ("Status", lambda v: v["status"]),
            ("Incident", lambda v: v["incident_number"] or ""),
            ("Crew on Duty", lambda v: ", ".join(v["crew"])),
        ])
        self.table.cellDoubleClicked.connect(self.edit_vehicle)
        self.content.addWidget(self.table)

    def load(self):
        self.table.show_records(self.api.get_vehicles())

    def new_vehicle(self):
        if VehicleDialog(self.api.create_vehicle, parent=self).exec():
            self.refresh()

    def edit_vehicle(self, row, column):
        vehicle = self.table.record(row)

        def save(data):
            self.api.update_vehicle(vehicle["id"], data)

        if VehicleDialog(save, vehicle, self).exec():
            self.refresh()
