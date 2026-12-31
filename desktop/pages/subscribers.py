from dialogs.subscriber_dialog import SubscriberDialog
from widgets.data_table import DataTable
from widgets.page import Page


class SubscribersPage(Page):

    def __init__(self, api):
        super().__init__(api, "Subscribers", "subscribers")

        self.logins = []

        button = self.add_button(
            self.header, "New Subscriber", self.new_subscriber, "add"
        )
        button.setObjectName("primary")

        self.table = DataTable([
            ("Name", lambda s: s["full_name"]),
            ("Phone", lambda s: s["phone"]),
            ("Address", lambda s: s["address"]),
            ("Login", lambda s: s["username"] or "Not connected"),
            ("Status", lambda s: "Active" if s["active"] else "Suspended"),
        ])
        self.table.cellDoubleClicked.connect(self.edit_subscriber)
        self.content.addWidget(self.table)

    def load(self):
        self.logins = self.api.get_available_subscriber_logins()
        self.table.show_records(self.api.get_subscribers())

    def new_subscriber(self):
        dialog = SubscriberDialog(
            self.api, self.api.create_subscriber, self.logins, parent=self
        )

        if dialog.exec():
            self.refresh()

    def edit_subscriber(self, row, column):
        subscriber = self.table.record(row)

        def save(data):
            self.api.update_subscriber(subscriber["id"], data)

        dialog = SubscriberDialog(self.api, save, self.logins, subscriber, self)

        if dialog.exec():
            self.refresh()
