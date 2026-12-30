"""Sin internet: el programa solo puede conectarse a esta misma PC."""

import ipaddress
import sys

_NAME_LOOKUPS = {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"}
_CONNECTIONS = {"socket.connect", "socket.sendto", "socket.sendmsg"}


class BlockedConnection(OSError):
    """Algo intentó salir de esta PC."""


def is_local(host: str | bytes | None) -> bool:
    if isinstance(host, bytes):
        host = host.decode("ascii", "replace")
    if host is None or host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def block_internet() -> None:
    """Corta, para todo el código Python del proceso, lo que no sea a esta PC.

    Es un respaldo de lo que ya cuida cada parte: alcanza también a las redirecciones y a las
    bibliotecas. Python no permite quitarlo una vez puesto.
    """
    sys.addaudithook(_check)


def _check(event: str, args: tuple) -> None:
    if event in _NAME_LOOKUPS:
        host = args[0]
    elif event in _CONNECTIONS and isinstance(args[1], tuple):  # si no, no es una dirección IP
        host = args[1][0]
    else:
        return
    if not is_local(host):
        raise BlockedConnection("SuperPet no se conecta a internet")
