from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout

import theme


class StatCard(QFrame):

    def __init__(self, title, value, color=theme.BLUE):
        super().__init__()

        self.setObjectName("card")
        self.setMinimumHeight(100)

        layout = QVBoxLayout()

        self.title = QLabel(title)
        self.title.setObjectName("cardTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.value = QLabel(str(value))
        self.value.setObjectName("cardValue")
        self.value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.color = color
        self.setAlert(False)

        layout.addStretch()
        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addStretch()

        self.setLayout(layout)

    def setAlert(self, alert):
        """Turn the whole card red, for something that needs attention now."""

        self.setProperty("alert", alert)
        self.value.setStyleSheet(f"color:{'white' if alert else self.color};")

        # Qt only looks at the property again when asked to
        for widget in (self, self.title):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def setValue(self, value):
        self.value.setText(str(value))
