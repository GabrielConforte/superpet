"""Una sola mascota a la vez: abrir el programa de nuevo muestra la que ya está."""

import getpass

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


def default_name() -> str:
    return f"SuperPet-{getpass.getuser()}"


class SingleInstance(QObject):
    woken = Signal()  # alguien volvió a abrir el programa

    def __init__(self, name: str, parent: QObject | None = None):
        super().__init__(parent)
        self._name = name
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._on_connection)

    def acquire(self) -> bool:
        """False si ya hay otra abierta; en ese caso le avisa."""
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        if socket.waitForConnected(500):
            socket.disconnectFromServer()
            return False
        QLocalServer.removeServer(self._name)  # pudo quedar de un cierre inesperado
        self._server.listen(self._name)
        return True

    def release(self) -> None:
        self._server.close()

    def _on_connection(self) -> None:
        self._server.nextPendingConnection().deleteLater()
        self.woken.emit()
