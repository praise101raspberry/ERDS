from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from services.api_client import APIError
from services.preferences import save_server_address, server_address

CONSOLE_ROLES = ("admin", "dispatcher")


class LoginDialog(QDialog):

    def __init__(self, api, parent=None, message=""):
        super().__init__(parent)

        self.api = api
        self.user = None

        self.setWindowTitle("ERDS Login")
        self.resize(450, 300)

        layout = QVBoxLayout()

        title = QLabel("Emergency Response Dispatch System")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.username = QLineEdit()
        self.username.setPlaceholderText("Username")

        self.password = QLineEdit()
        self.password.setPlaceholderText("Password")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)

        # Where the server is only matters, and can only change, at the first login
        self.server = QLineEdit(server_address())
        self.server.setPlaceholderText("Server address")
        self.server.setToolTip("The address of the ERDS server")
        self.server.setVisible(parent is None)

        self.message = QLabel(message)
        self.message.setWordWrap(True)
        self.message.setStyleSheet("color:#C0392B;")

        # The default button, so pressing Enter logs in
        login_button = QPushButton("Login")
        login_button.setDefault(True)
        login_button.clicked.connect(self.log_in)

        layout.addWidget(title)
        layout.addWidget(self.username)
        layout.addWidget(self.password)
        layout.addWidget(self.server)
        layout.addWidget(self.message)
        layout.addWidget(login_button)

        self.setLayout(layout)

    def use_server(self):
        """Use the server address that was typed in. Returns False if invalid."""

        address = self.server.text().strip().rstrip("/")

        if not address.startswith(("http://", "https://")):
            self.message.setText(
                "The server address must start with http:// or https://"
            )
            return False

        self.api.base_url = address

        return True

    def log_in(self):
        if self.parent() is None and not self.use_server():
            return

        try:
            user = self.api.login(
                self.username.text().strip(),
                self.password.text()
            )
        except APIError as error:
            self.message.setText(str(error))
            self.password.clear()
            return

        if user["role"] not in CONSOLE_ROLES:
            self.api.logout()
            self.message.setText("This account cannot use the dispatcher console.")
            self.password.clear()
            return

        if self.parent() is None:
            save_server_address(self.api.base_url)

        self.user = user
        self.accept()
