from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
)

from services.api_client import APIError


class FormDialog(QDialog):
    """A form that stays open, with the reason, if saving fails.

    Subclasses add rows to self.form and implement data().
    """

    def __init__(self, title, save, parent=None):
        super().__init__(parent)

        self.save = save

        self.setWindowTitle(title)
        self.setMinimumWidth(400)

        self.form = QFormLayout()

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setObjectName("error")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("primary")
        buttons.accepted.connect(self.submit)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(self.form)
        layout.addWidget(self.error_label)
        layout.addWidget(buttons)

    def data(self):
        raise NotImplementedError

    def submit(self):
        try:
            self.save(self.data())
        except APIError as error:
            self.error_label.setText(str(error))
        else:
            self.accept()
