from PyQt6.QtWidgets import QLabel

from widgets.map_view import MapView
from widgets.page import Page


class MapPage(Page):

    def __init__(self, api):
        super().__init__(api, "🗺️ Live Map")

        self.missing_label = QLabel()
        self.missing_label.setWordWrap(True)
        self.content.addWidget(self.missing_label)

        self.map = MapView("index.html")
        self.map.ready.connect(self.refresh)
        self.content.addWidget(self.map, 1)

    def load(self):
        # The page calls refresh() itself once it is ready
        if not self.map.is_ready:
            return

        incidents = self.api.get_incidents()
        vehicles = self.api.get_vehicles()

        self.show_missing(incidents)
        self.map.call(
            "updateMap",
            self.api.get_map_incidents(),
            [v for v in vehicles if v["latitude"] is not None],
        )

    def show_missing(self, incidents):
        """Say which open incidents the map cannot show."""

        missing = [
            i["incident_number"]
            for i in incidents
            if i["status"] != "Closed" and i["latitude"] is None
        ]

        self.missing_label.setVisible(bool(missing))
        self.missing_label.setText(
            f"⚠️ Open incidents without a location: {', '.join(missing)}. "
            "Open them on the Incidents page and choose “Set on map”."
        )

    def move_vehicle(self, vehicle):
        if self.map.is_ready:
            self.map.call("updateVehicle", vehicle)
