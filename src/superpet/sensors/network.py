"""Si la PC tiene internet, según Windows. SuperPet no se conecta a nada para averiguarlo."""

import sys

from . import winrt_thread
from .readings import MISSING_COMPONENT, NetworkReading


def read_network() -> NetworkReading:
    if sys.platform != "win32":
        return NetworkReading(error="solo en Windows")
    try:
        return NetworkReading(online=_online())
    except ImportError:
        return NetworkReading(error=MISSING_COMPONENT)
    except Exception as e:  # igual que en music.py
        return NetworkReading(error=f"Windows no lo informa: {winrt_thread.cause(e)}")


def _online() -> bool:
    from winrt.windows.networking.connectivity import (
        NetworkConnectivityLevel as Level,
    )
    from winrt.windows.networking.connectivity import NetworkInformation

    winrt_thread.prepare()
    profile = NetworkInformation.get_internet_connection_profile()
    # LOCAL_ACCESS: hay red, pero no llega a internet (por ejemplo, el módem sin servicio).
    return profile is not None and profile.get_network_connectivity_level() not in (
        Level.NONE,
        Level.LOCAL_ACCESS,
    )
