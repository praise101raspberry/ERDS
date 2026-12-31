from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton

import theme
from services.formatting import kind


def is_waiting(incident):
    """Critical, and nobody has been sent yet."""

    return incident["priority"] == "Critical" and incident["status"] in ("New", None)


class AlarmBanner(QFrame):
    """Shown on every page while a critical incident waits for a unit.

    Silencing stops the sound for those incidents only. The banner stays until
    somebody is sent, and a new critical incident sounds the alarm again.
    """

    # The id of the incident to dispatch
    chosen = pyqtSignal(int)

    def __init__(self, alarm):
        super().__init__()

        self.alarm = alarm
        self.waiting = []
        self.silenced = set()

        self.setObjectName("alarmBanner")

        picture = QLabel()
        picture.setPixmap(theme.picture("dispatch", "white", 28))

        self.label = QLabel()
        # Addresses are typed in by people, and must never be read as HTML
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setWordWrap(True)

        self.dispatch_button = QPushButton("Dispatch now")
        self.dispatch_button.clicked.connect(self.choose)
        self.silence_button = QPushButton("Silence")
        self.silence_button.clicked.connect(self.silence)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 10, 20, 10)
        layout.setSpacing(12)
        layout.addWidget(picture)
        layout.addWidget(self.label, 1)
        layout.addWidget(self.dispatch_button)
        layout.addWidget(self.silence_button)

        self.hide()

    def show_incidents(self, incidents):
        """Take the open incidents, and warn about those that need it."""

        # The one that has waited longest comes first
        self.waiting = sorted(filter(is_waiting, incidents), key=lambda i: i["id"])
        ids = {incident["id"] for incident in self.waiting}
        self.silenced &= ids

        self.setVisible(bool(self.waiting))

        if self.waiting:
            self.label.setText(self.message())

        if ids - self.silenced:
            if not self.alarm.is_on:
                # Also asks for attention when another program is in front
                QApplication.alert(self.window())

            self.alarm.start()
        else:
            self.alarm.stop()

        self.silence_button.setVisible(self.alarm.is_on)

    def message(self):
        first = self.waiting[0]
        text = f"{kind(first)}: {first['address']}"

        if len(self.waiting) > 1:
            text = f"{len(self.waiting)} critical incidents are waiting. First: {text}"
        else:
            text = f"CRITICAL and waiting for a unit. {text}"

        if not self.alarm.can_be_heard():
            text += "\nThis computer cannot play the alarm sound."

        return text

    def choose(self):
        self.silence()
        self.chosen.emit(self.waiting[0]["id"])

    def silence(self):
        self.silenced = {incident["id"] for incident in self.waiting}
        self.alarm.stop()
        self.silence_button.hide()
