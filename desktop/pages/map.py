from PyQt6.QtWidgets import QLabel

from widgets.map_view import MapView, move_vehicle, show_live_map
from widgets.page import Page


class MapPage(Page):

    def __init__(self, api):
        super().__init__(api, "Live Map", "map")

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

        incidents = self.api.get_active_incidents()

        self.show_missing(incidents)
        show_live_map(self.map, self.api)

    def show_missing(self, incidents):
        """Say which open incidents the map cannot show."""

        missing = [
            i["incident_number"]
            for i in incidents
            if i["latitude"] is None
        ]

        self.missing_label.setVisible(bool(missing))
        self.missing_label.setText(
            f"Open incidents without a location: {', '.join(missing)}. "
            "Open them on the Incidents page and choose “Set on map”."
        )

    def move_vehicle(self, vehicle):
        move_vehicle(self.map, vehicle)
