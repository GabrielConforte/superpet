"""Junta todas las lecturas en un Snapshot."""

from concurrent.futures import ThreadPoolExecutor

from ..config import Config
from .cpu_temp import read_cpu_temp
from .gpu import GpuSensor
from .ollama import read_ollama
from .readings import Snapshot
from .runner import RunnerSensor
from .system import read_system


class Monitor:
    def __init__(self, config: Config):
        self._config = config
        self._gpu = GpuSensor(config.gpu.indice)
        self._runner = RunnerSensor()
        # En paralelo: un servicio apagado puede tardar hasta el timeout en fallar.
        self._pool = ThreadPoolExecutor(max_workers=5, thread_name_prefix="sensor")

    def read(self) -> Snapshot:
        gpu = self._pool.submit(self._gpu.read)
        system = self._pool.submit(read_system)
        cpu_temp = self._pool.submit(read_cpu_temp, self._config.libre_hardware_monitor.url)
        ollama = self._pool.submit(read_ollama, self._config.ollama.url)
        runner = self._pool.submit(self._runner.read)
        return Snapshot(
            gpu.result(), system.result(), cpu_temp.result(), ollama.result(), runner.result()
        )

    def close(self) -> None:
        self._pool.shutdown()
        self._gpu.close()

    def __enter__(self) -> "Monitor":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
