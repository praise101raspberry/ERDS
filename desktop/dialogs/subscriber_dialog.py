from PyQt6.QtWidgets import QCheckBox, QComboBox, QLineEdit

from dialogs.form_dialog import FormDialog
from widgets.location_field import LocationField


class SubscriberDialog(FormDialog):

    def __init__(self, api, save, logins, subscriber=None, parent=None):
        super().__init__(
            "Edit Subscriber" if subscriber else "New Subscriber", save, parent
        )

        saved = subscriber or {
            "full_name": "", "phone": "", "address": "", "notes": "",
            "username": None, "active": True,
        }

        self.full_name = QLineEdit(saved["full_name"])
        self.phone = QLineEdit(saved["phone"])
        self.address = QLineEdit(saved["address"])
        self.location = LocationField(api, self.address, subscriber)
        self.notes = QLineEdit(saved["notes"])
        self.notes.setPlaceholderText("For guards: gate code, dogs, alarm")

        self.username = QComboBox()
        self.username.addItem("None: cannot use the phone app", None)

        # Their own login is in use, so it is not in the list of available ones
        if saved["username"]:
            logins = [saved["username"], *logins]

        for login in logins:
            self.username.addItem(login, login)

        self.username.setCurrentIndex(self.username.findData(saved["username"]))

        self.active = QCheckBox("Can send alerts")
        self.active.setChecked(saved["active"])

        self.form.addRow("Full name:", self.full_name)
        self.form.addRow("Phone:", self.phone)
        self.form.addRow("Address:", self.address)
        self.form.addRow("Location:", self.location)
        self.form.addRow("Access notes:", self.notes)
        self.form.addRow("Login account:", self.username)
        self.form.addRow("Active:", self.active)

    def data(self):
        return {
            "full_name": self.full_name.text(),
            "phone": self.phone.text(),
            "address": self.address.text(),
            **self.location.data(),
            "notes": self.notes.text(),
            "username": self.username.currentData(),
            "active": self.active.isChecked(),
        }
