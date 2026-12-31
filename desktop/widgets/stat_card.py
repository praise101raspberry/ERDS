from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

import theme


class StatCard(QFrame):

    def __init__(self, title, value, color=theme.BLUE, icon=None):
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
        self.picture = None

        layout.addStretch()

        if icon:
            # Compact: an icon and the title, with the number below them
            layout.setContentsMargins(16, 10, 16, 10)
            self.icon = icon
            self.picture = QLabel()
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(self.picture)
            row.addWidget(self.title, 1)
            layout.addLayout(row)
            self.title.setAlignment(Qt.AlignmentFlag.AlignLeft)
            self.value.setAlignment(Qt.AlignmentFlag.AlignLeft)
        else:
            layout.addWidget(self.title)

        layout.addWidget(self.value)
        layout.addStretch()

        self.setLayout(layout)
        self.setAlert(False)

    def setAlert(self, alert):
        """Turn the whole card red, for something that needs attention now."""

        self.setProperty("alert", alert)
        self.value.setStyleSheet(f"color:{'white' if alert else self.color};")

        if self.picture:
            self.picture.setPixmap(
                theme.picture(self.icon, "white" if alert else self.color, 18)
            )

        # Qt only looks at the property again when asked to
        for widget in (self, self.title):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def setValue(self, value):
        self.value.setText(str(value))
