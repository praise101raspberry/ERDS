from pathlib import Path
import json

from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtWebEngineWidgets import QWebEngineView
from pages.web_page import WebPage


class MapPage(QWidget):

    def __init__(self, api):
        super().__init__()

        print("Map page loaded")

        self.api = api

        layout = QVBoxLayout(self)

        self.browser = QWebEngineView()

        self.browser.setPage(WebPage(self.browser))

        html = (
            Path(__file__).parent.parent
            / "maps"
            / "index.html"
        )

        self.browser.load(
            QUrl.fromLocalFile(str(html.resolve()))
        )

        # Wait until the HTML finishes loading
        self.browser.loadFinished.connect(self.on_page_loaded)

        layout.addWidget(self.browser)

    def on_page_loaded(self, ok):

        if not ok:
            print("Failed to load map page.")
            return

        print("Map HTML loaded.")

        self.refresh_map()

    def refresh(self):
        self.refresh_map()

    def refresh_map(self):

        try:

            incidents = self.api.get_map_incidents()

            print(f"Loaded {len(incidents)} incidents")

            js = f"""
            console.log("Python is calling updateIncidents");

            if (typeof updateIncidents === 'function') {{
                console.log("Function exists");
                updateIncidents({json.dumps(incidents)});
            }} else {{
                console.log("Function NOT FOUND");
            }}
            """

            self.browser.page().runJavaScript(js)

        except Exception as e:

            print("Failed to load incidents:")
            print(e)