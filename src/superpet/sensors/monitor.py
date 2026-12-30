"""Junta todas las lecturas en un Snapshot."""

from concurrent.futures import ThreadPoolExecutor

from ..config import Config
from .apps import AppsSensor
from .cpu_temp import read_cpu_temp
from .disk import DiskSensor
from .gpu import GpuSensor
from .music import MusicSensor
from .network import read_network
from .ollama import read_ollama
from .readings import (
    DISABLED,
    AppsReading,
    CpuTempReading,
    DiskReading,
    GpuReading,
    MusicReading,
    NetworkReading,
    OllamaReading,
    RunnerReading,
    Snapshot,
)
from .runner import RunnerSensor
from .system import read_system


class Monitor:
    def __init__(self, config: Config):
        self._config = config
        self._gpu = GpuSensor(config.gpu.indice)
        self._runner = RunnerSensor()
        self._music = MusicSensor()
        self._apps = AppsSensor()
        self._disk = DiskSensor()
        # En paralelo: un servicio apagado puede tardar hasta el timeout en fallar.
        self._pool = ThreadPoolExecutor(max_workers=9, thread_name_prefix="sensor")

    def configure(self, config: Config) -> None:
        """Vale desde la próxima lectura. Se puede llamar desde otro hilo."""
        self._config = config

    def read(self) -> Snapshot:
        config, enabled = self._config, self._config.capacidades

        def submit(on: bool, off_reading, func, *args):
            return self._pool.submit(func, *args) if on else self._pool.submit(lambda: off_reading)

        gpu = submit(enabled.vigilar_gpu, GpuReading(error=DISABLED), self._gpu.read)
        system = self._pool.submit(read_system)
        cpu_temp = submit(
            enabled.vigilar_cpu_temp,
            CpuTempReading(error=DISABLED),
            read_cpu_temp,
            config.libre_hardware_monitor.url,
        )
        ollama = submit(
            enabled.vigilar_ollama, OllamaReading(error=DISABLED), read_ollama, config.ollama.url
        )
        runner = submit(enabled.vigilar_ollama, RunnerReading(), self._runner.read)
        music = submit(
            enabled.vigilar_musica,
            MusicReading(error=DISABLED),
            self._music.read,
            enabled.letrero_musica,
        )
        network = submit(enabled.vigilar_internet, NetworkReading(error=DISABLED), read_network)
        apps = submit(enabled.vigilar_programas, AppsReading(error=DISABLED), self._apps.read)
        disk = submit(enabled.vigilar_disco, DiskReading(error=DISABLED), self._disk.read)
        return Snapshot(
            gpu.result(),
            system.result(),
            cpu_temp.result(),
            ollama.result(),
            runner.result(),
            music.result(),
            network.result(),
            apps.result(),
            disk.result(),
        )

    def close(self) -> None:
        self._pool.shutdown()
        self._gpu.close()

    def __enter__(self) -> "Monitor":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
