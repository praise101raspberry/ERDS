from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

import theme
from services.api_client import APIError

REFRESH_FAILED = "Could not refresh"


class Page(QWidget):
    """A screen with a title, a refresh button and a place for errors.

    Subclasses implement load(), which may raise APIError.
    """

    def __init__(self, api, title, icon):
        super().__init__()

        self.api = api

        self.content = QVBoxLayout(self)
        self.content.setSpacing(12)
        self.header = QHBoxLayout()

        label = QLabel(title)
        label.setObjectName("title")

        picture = QLabel()
        picture.setPixmap(theme.picture(icon, theme.ALARM, 26))
        self.header.addWidget(picture)
        self.header.addWidget(label)
        self.header.addStretch()
        self.add_button(self.header, "Refresh", self.refresh, "refresh")

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setObjectName("error")
        self.error_label.hide()

        self.content.addLayout(self.header)
        self.content.addWidget(self.error_label)

    def add_button(self, layout, text, action, icon=None):
        button = QPushButton(text)

        if icon:
            theme.add_icon(button, icon)

        button.clicked.connect(lambda: action())
        layout.addWidget(button)

        return button

    def show_error(self, message):
        self.error_label.setText(message)
        self.error_label.setVisible(bool(message))

    def load(self):
        raise NotImplementedError

    def refresh(self):
        """Reload from the server. On failure, keep showing the last data."""

        try:
            self.load()
        except APIError as error:
            self.show_error(f"{REFRESH_FAILED}: {error}")
        else:
            self.show_error("")

    def live_refresh(self):
        """Reload after someone else's change, keeping a message being read."""

        message = self.error_label.text()
        self.refresh()

        if not self.error_label.text() and not message.startswith(REFRESH_FAILED):
            self.show_error(message)

    def perform(self, action):
        """Run a change, then reload to show what is true on the server."""

        try:
            action()
        except APIError as error:
            self.refresh()
            self.show_error(str(error))
        else:
            self.refresh()
