from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

import theme
from dialogs.location_dialog import LocationDialog


class LocationField(QWidget):
    """Shows an incident's map position, with a button to change it."""

    def __init__(self, api, address_input, incident=None):
        super().__init__()

        self.api = api
        self.address_input = address_input
        self.position = None

        if incident and incident["latitude"] is not None:
            self.position = [incident["latitude"], incident["longitude"]]

        # The address the position was chosen for
        self.position_address = address_input.text()

        self.label = QLabel()
        self.label.setWordWrap(True)

        button = QPushButton("Set on map")
        theme.add_icon(button, "map")
        button.setAutoDefault(False)
        button.clicked.connect(self.choose)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label, 1)
        layout.addWidget(button)

        address_input.textChanged.connect(self.show_state)
        self.show_state()

    def show_state(self):
        if not self.position:
            text = "Not on the map yet"
        elif self.address_input.text() != self.position_address:
            text = "The address changed. Check the location."
        else:
            text = f"{self.position[0]:.5f}, {self.position[1]:.5f}"

        self.label.setText(text)

    def choose(self):
        dialog = LocationDialog(
            self.api, self.address_input.text(), self.position, self
        )

        if dialog.exec():
            self.set_position(dialog.position)

    def set_position(self, position):
        self.position = position
        self.position_address = self.address_input.text()
        self.show_state()

    def data(self):
        latitude, longitude = self.position or (None, None)

        return {"latitude": latitude, "longitude": longitude}
