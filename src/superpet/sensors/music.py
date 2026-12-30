"""Si se está reproduciendo música, según los controles multimedia de Windows.

Es la misma información que muestra Windows al subir el volumen: la publican Spotify, los
navegadores y casi cualquier reproductor. No se escucha el audio. El título solo se pide si el
letrero está activado, y no se guarda en ningún lado.
"""

import sys

from . import winrt_thread
from .readings import MISSING_COMPONENT, MusicReading

TIMEOUT = 2  # segundos
MAX_LENGTH = 120


class MusicSensor:
    def __init__(self):
        self._manager = None

    def read(self, with_song: bool = False) -> MusicReading:
        if sys.platform != "win32":
            return MusicReading(error="solo en Windows")
        try:
            session = self._playing()
        except ImportError:
            return MusicReading(error=MISSING_COMPONENT)
        except Exception as e:
            # Amplio a propósito: es código nativo de Windows, y por un adorno no se corta todo.
            self._manager = None
            return MusicReading(error=f"Windows no lo informa: {winrt_thread.cause(e)}")
        if session is None:
            return MusicReading(playing=False)
        return MusicReading(playing=True, song=_song(session) if with_song else None)

    def _playing(self):
        """El programa que está reproduciendo, o None."""
        # Import tardío: solo existe en Windows, y no hace falta si el usuario lo apagó.
        from winrt.windows.media import MediaPlaybackType
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as Manager,
        )
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
        )

        winrt_thread.prepare()
        if self._manager is None:
            self._manager = _wait(Manager.request_async())
        for session in self._manager.get_sessions():
            info = session.get_playback_info()
            if (
                info is not None
                and info.playback_status == Status.PLAYING
                and info.playback_type != MediaPlaybackType.VIDEO
            ):
                return session
        return None


def _wait(request):
    request.wait(TIMEOUT)
    return request.get_results()


def _song(session) -> str | None:
    """«Título – Artista», o None si el programa no lo informa."""
    try:
        properties = _wait(session.try_get_media_properties_async())
        parts = (_clean(properties.title), _clean(properties.artist))
    except Exception:  # puede cambiar de canción justo ahora; que suena ya se sabe
        return None
    return " – ".join(filter(None, parts))[:MAX_LENGTH] or None if parts[0] else None


def _clean(text: str | None) -> str:
    printable = "".join(char if char.isprintable() else " " for char in text or "")
    return " ".join(printable.split())
