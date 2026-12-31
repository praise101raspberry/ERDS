import json

from PyQt6.QtCore import QObject, QTimer, QUrl, pyqtSignal
from PyQt6.QtNetwork import QAbstractSocket, QNetworkRequest
from PyQt6.QtWebSockets import QWebSocket

RETRY_MS = 5000

# Changes arriving close together cause a single reload
SETTLE_MS = 300


class LiveUpdates(QObject):
    """Listens for changes made by other people, reconnecting when needed."""

    changed = pyqtSignal()
    moved = pyqtSignal(dict)
    connection_changed = pyqtSignal(bool)

    def __init__(self, api, parent=None):
        super().__init__(parent)

        self.api = api
        self.is_connected = False

        self.socket = QWebSocket(parent=self)
        self.socket.connected.connect(self.on_connected)
        self.socket.disconnected.connect(self.on_disconnected)
        self.socket.textMessageReceived.connect(self.on_message)

        # Checking regularly also covers attempts that fail without a signal
        self.retry = QTimer(self)
        self.retry.setInterval(RETRY_MS)
        self.retry.timeout.connect(self.connect_if_needed)

        self.settle = QTimer(self)
        self.settle.setSingleShot(True)
        self.settle.setInterval(SETTLE_MS)
        self.settle.timeout.connect(self.changed)

    def start(self):
        self.retry.start()
        self.connect_if_needed()

    def stop(self):
        self.retry.stop()
        self.settle.stop()
        self.socket.abort()

    def connect_if_needed(self):
        unconnected = QAbstractSocket.SocketState.UnconnectedState

        if self.socket.state() != unconnected or not self.api.token:
            return

        address = self.api.base_url.replace("http", "ws", 1) + "/live"
        request = QNetworkRequest(QUrl(address))
        request.setRawHeader(
            b"Authorization", f"Bearer {self.api.token}".encode()
        )
        self.socket.open(request)

    def on_connected(self):
        self.is_connected = True
        self.connection_changed.emit(True)

        # Catch up on anything missed while disconnected
        self.settle.start()

    def on_disconnected(self):
        self.connection_changed.emit(False)

        # Also called for each failed attempt while the server is down
        if not self.is_connected:
            return

        self.is_connected = False

        # If the login expired, reloading asks for a new one
        self.settle.start()

    def on_message(self, text):
        message = json.loads(text)

        if message["type"] == "moved":
            self.moved.emit(message["vehicle"])
        elif not self.settle.isActive():
            self.settle.start()
