from PyQt6.QtWidgets import QCheckBox, QComboBox, QLineEdit

from dialogs.form_dialog import FormDialog
from dialogs.vehicle_dialog import SERVICES


class ResponderDialog(FormDialog):

    def __init__(self, save, vehicles, logins, responder=None, parent=None):
        super().__init__(
            "Edit Responder" if responder else "New Responder", save, parent
        )

        self.full_name = QLineEdit()
        self.phone = QLineEdit()
        self.username = QComboBox()
        self.username.addItem("None: cannot use the phone app", None)

        # Their own login is in use, so it is not in the list of available ones
        if responder and responder["username"]:
            logins = [responder["username"], *logins]

        for login in logins:
            self.username.addItem(login, login)

        self.service = QComboBox()
        self.service.addItems(SERVICES)
        self.vehicle = QComboBox()
        self.vehicle.addItem("None", None)

        for vehicle in vehicles:
            self.vehicle.addItem(
                f"{vehicle['call_sign']} ({vehicle['service']})", vehicle["id"]
            )

        self.on_duty = QCheckBox()
        self.on_duty.setChecked(True)

        if responder:
            self.full_name.setText(responder["full_name"])
            self.phone.setText(responder["phone"])
            self.username.setCurrentIndex(
                self.username.findData(responder["username"])
            )
            self.service.setCurrentText(responder["service"])
            self.vehicle.setCurrentIndex(
                self.vehicle.findData(responder["vehicle_id"])
            )
            self.on_duty.setChecked(responder["on_duty"])

        self.form.addRow("Full name:", self.full_name)
        self.form.addRow("Phone:", self.phone)
        self.form.addRow("Service:", self.service)
        self.form.addRow("Vehicle:", self.vehicle)
        self.form.addRow("On duty:", self.on_duty)
        self.form.addRow("Login account:", self.username)

    def data(self):
        return {
            "full_name": self.full_name.text(),
            "phone": self.phone.text(),
            "service": self.service.currentText(),
            "vehicle_id": self.vehicle.currentData(),
            "on_duty": self.on_duty.isChecked(),
            "username": self.username.currentData(),
        }
