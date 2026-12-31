from widgets.map_view import MapView
from widgets.page import Page


class MapPage(Page):

    def __init__(self, api):
        super().__init__(api, "🗺️ Live Map")

        self.map = MapView("index.html")
        self.map.ready.connect(self.refresh)
        self.content.addWidget(self.map, 1)

    def load(self):
        # The page calls refresh() itself once it is ready
        if not self.map.is_ready:
            return

        self.map.call(
            "updateMap",
            self.api.get_map_incidents(),
            [v for v in self.api.get_vehicles() if v["latitude"] is not None],
        )

    def move_vehicle(self, vehicle):
        if self.map.is_ready:
            self.map.call("updateVehicle", vehicle)
