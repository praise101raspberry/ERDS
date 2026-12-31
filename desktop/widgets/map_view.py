import json
from pathlib import Path

from PyQt6.QtCore import QUrl, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWebEngineCore import QWebEngineSettings
from PyQt6.QtWebEngineWidgets import QWebEngineView

import theme
from pages.web_page import WebPage

MAPS = Path(__file__).resolve().parents[1] / "maps"


class MapView(QWebEngineView):
    """Shows one of the map pages and calls JavaScript functions in it."""

    ready = pyqtSignal()

    def __init__(self, page):
        super().__init__()

        self.is_ready = False

        self.setPage(WebPage(self))
        # Instead of a white flash while the map loads
        self.page().setBackgroundColor(QColor(theme.BACKGROUND))

        # Without this, Qt stops our local page from loading the map images
        self.settings().setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True
        )

        self.loadFinished.connect(self.on_loaded)
        self.load(QUrl.fromLocalFile(str(MAPS / page)))

    def on_loaded(self, ok):
        self.is_ready = ok

        if ok:
            self.ready.emit()

    def call(self, function, *arguments, then=None):
        """Call a function in the page. Its result is passed to then."""

        script = f"{function}({', '.join(json.dumps(a) for a in arguments)})"

        if then:
            self.page().runJavaScript(script, then)
        else:
            self.page().runJavaScript(script)


def show_live_map(view, api):
    """Put the open incidents, and vehicles with a known position, on the map."""

    vehicles = api.get_vehicles()

    view.call(
        "updateMap",
        api.get_map_incidents(),
        [v for v in vehicles if v["latitude"] is not None],
    )


def move_vehicle(view, vehicle):
    if view.is_ready:
        view.call("updateVehicle", vehicle)
