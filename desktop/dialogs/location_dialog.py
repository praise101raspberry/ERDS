from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

import theme
from services.api_client import APIError
from widgets.map_view import MapView


class LocationDialog(QDialog):
    """Choose a position by clicking the map, or by looking up an address."""

    def __init__(self, api, address, position=None, parent=None):
        super().__init__(parent)

        self.api = api
        self.position = position
        self.matches = []

        self.setWindowTitle("Choose Location")
        self.resize(900, 700)

        self.address = QLineEdit(address)
        self.address.setPlaceholderText("Address")

        find_button = QPushButton("Find address")
        theme.add_icon(find_button, "search")
        find_button.setAutoDefault(False)
        find_button.setToolTip("Sends only this address to the address lookup service")
        find_button.clicked.connect(self.find_address)

        search = QHBoxLayout()
        search.addWidget(self.address)
        search.addWidget(find_button)

        self.message = QLabel("Click the map to set the location.")
        self.message.setWordWrap(True)

        self.results = QListWidget()
        self.results.setMaximumHeight(110)
        self.results.hide()
        self.results.currentRowChanged.connect(self.show_match)

        self.map = MapView("picker.html")
        self.map.ready.connect(self.show_position)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setObjectName("primary")
        buttons.accepted.connect(self.confirm)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(search)
        layout.addWidget(self.message)
        layout.addWidget(self.results)
        layout.addWidget(self.map, 1)
        layout.addWidget(buttons)

    def show_position(self):
        if self.position:
            self.map.call("setLocation", *self.position, True)

    def find_address(self):
        try:
            self.matches = self.api.find_address(self.address.text())
        except APIError as error:
            self.matches = []
            self.message.setText(str(error))
        else:
            self.message.setText(
                "Check the marker is in the right place. Click the map to move it."
                if self.matches
                else "Address not found. Click the map to set the location."
            )

        self.results.clear()
        self.results.addItems([match["name"] for match in self.matches])
        self.results.setVisible(bool(self.matches))

        if self.matches:
            self.results.setCurrentRow(0)

    def show_match(self, row):
        if row >= 0:
            match = self.matches[row]
            self.map.call("setLocation", match["latitude"], match["longitude"], True)

    def confirm(self):
        self.map.call("getLocation", then=self.finish)

    def finish(self, position):
        if not position:
            self.message.setText("Click the map to set the location first.")
            return

        self.position = position
        self.accept()
