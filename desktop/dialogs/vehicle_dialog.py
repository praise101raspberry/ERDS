from PyQt6.QtWidgets import QCheckBox, QComboBox, QLineEdit

from dialogs.form_dialog import FormDialog

SERVICES = ["Police", "EMS", "Fire", "Armed Response"]


class VehicleDialog(FormDialog):

    def __init__(self, save, vehicle=None, parent=None):
        super().__init__("Edit Vehicle" if vehicle else "New Vehicle", save, parent)

        self.call_sign = QLineEdit()
        self.service = QComboBox()
        self.service.addItems(SERVICES)
        self.in_service = QCheckBox("Can be dispatched")
        self.in_service.setChecked(True)

        if vehicle:
            self.call_sign.setText(vehicle["call_sign"])
            self.service.setCurrentText(vehicle["service"])
            self.in_service.setChecked(vehicle["in_service"])

        self.form.addRow("Call sign:", self.call_sign)
        self.form.addRow("Service:", self.service)
        self.form.addRow("In service:", self.in_service)

    def data(self):
        return {
            "call_sign": self.call_sign.text(),
            "service": self.service.currentText(),
            "in_service": self.in_service.isChecked(),
        }
