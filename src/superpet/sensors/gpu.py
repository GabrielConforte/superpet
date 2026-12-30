"""GPU NVIDIA a través de NVML, la biblioteca que instala el driver."""

import pynvml

from .readings import GpuReading


class GpuSensor:
    def __init__(self, index: int = 0):
        self._index = index
        self._handle = None

    def read(self) -> GpuReading:
        try:
            if self._handle is None:
                self._open()
            name = pynvml.nvmlDeviceGetName(self._handle)
            temp = self._optional(
                pynvml.nvmlDeviceGetTemperature, self._handle, pynvml.NVML_TEMPERATURE_GPU
            )
            load = self._optional(pynvml.nvmlDeviceGetUtilizationRates, self._handle)
            memory = self._optional(pynvml.nvmlDeviceGetMemoryInfo, self._handle)
        except pynvml.NVMLError as e:
            # Se cierra para reintentar desde cero en la próxima lectura
            # (por ejemplo, si el driver se actualizó mientras corríamos).
            self.close()
            return GpuReading(error=self._explain(e))
        return GpuReading(
            name=name,
            temp_c=None if temp is None else float(temp),
            load_pct=None if load is None else float(load.gpu),
            vram_used=None if memory is None else memory.used,
            vram_total=None if memory is None else memory.total,
        )

    def close(self) -> None:
        if self._handle is not None:
            self._handle = None
            try:
                pynvml.nvmlShutdown()
            except pynvml.NVMLError:
                pass

    def _open(self) -> None:
        pynvml.nvmlInit()
        try:
            self._handle = pynvml.nvmlDeviceGetHandleByIndex(self._index)
        except pynvml.NVMLError:
            pynvml.nvmlShutdown()
            raise

    @staticmethod
    def _optional(func, *args):
        """Algunas placas no informan todos los datos; eso no invalida los demás."""
        try:
            return func(*args)
        except pynvml.NVMLError_NotSupported:
            return None

    def _explain(self, error: pynvml.NVMLError) -> str:
        if isinstance(error, pynvml.NVMLError_LibraryNotFound | pynvml.NVMLError_DriverNotLoaded):
            return "no se encontró el driver de NVIDIA"
        if isinstance(error, pynvml.NVMLError_InvalidArgument | pynvml.NVMLError_NotFound):
            return f"no hay una placa NVIDIA con índice {self._index}"
        return f"error de NVML: {error}"
