from dialogs.responder_dialog import ResponderDialog
from widgets.data_table import DataTable
from widgets.page import Page


class RespondersPage(Page):

    def __init__(self, api):
        super().__init__(api, "👮 Responders")

        self.vehicles = []

        self.add_button(self.header, "➕ New Responder", self.new_responder)

        self.table = DataTable([
            ("Name", lambda r: r["full_name"]),
            ("Phone", lambda r: r["phone"]),
            ("Service", lambda r: r["service"]),
            ("Vehicle", lambda r: r["vehicle_call_sign"] or ""),
            ("Duty", lambda r: "On duty" if r["on_duty"] else "Off duty"),
        ])
        self.table.cellDoubleClicked.connect(self.edit_responder)
        self.content.addWidget(self.table)

    def load(self):
        self.vehicles = self.api.get_vehicles()
        self.table.show_records(self.api.get_responders())

    def new_responder(self):
        dialog = ResponderDialog(
            self.api.create_responder, self.vehicles, parent=self
        )

        if dialog.exec():
            self.refresh()

    def edit_responder(self, row, column):
        responder = self.table.record(row)

        def save(data):
            self.api.update_responder(responder["id"], data)

        if ResponderDialog(save, self.vehicles, responder, self).exec():
            self.refresh()
