"""Si se está reproduciendo música, según los controles multimedia de Windows.

Es la misma información que muestra Windows al subir el volumen: la publican Spotify, los
navegadores y casi cualquier reproductor. No se escucha el audio ni se lee qué está sonando.
"""

import sys

from .readings import MusicReading

TIMEOUT = 2  # segundos


class MusicSensor:
    def __init__(self):
        self._manager = None

    def read(self) -> MusicReading:
        if sys.platform != "win32":
            return MusicReading(error="solo en Windows")
        try:
            return MusicReading(playing=self._playing())
        except ImportError:
            return MusicReading(error="falta un componente: volvé a instalar SuperPet")
        except Exception:
            # Amplio a propósito: es código nativo de Windows, y por un adorno no se corta todo.
            self._manager = None
            return MusicReading(error="Windows no lo informa")

    def _playing(self) -> bool:
        # Import tardío: solo existe en Windows, y no hace falta si el usuario lo apagó.
        from winrt.windows.media import MediaPlaybackType
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as Manager,
        )
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
        )

        if self._manager is None:
            from winrt.runtime import ApartmentType, init_apartment

            init_apartment(ApartmentType.MULTI_THREADED)
            request = Manager.request_async()
            request.wait(TIMEOUT)
            self._manager = request.get_results()
        infos = [session.get_playback_info() for session in self._manager.get_sessions()]
        return any(
            info.playback_status == Status.PLAYING
            and info.playback_type != MediaPlaybackType.VIDEO
            for info in infos
            if info is not None
        )
