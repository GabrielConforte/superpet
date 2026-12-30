"""Estados de ánimo de la mascota y cómo se deciden."""

from dataclasses import dataclass
from enum import StrEnum

from .config import Capacidades, Umbrales
from .sensors import DISABLED, AppUsage, Snapshot


class Mood(StrEnum):
    """El valor es el nombre del archivo de animación y de la sección en mascota.toml."""

    NORMAL = "normal"
    NORMAL_MUSIC = "normal_musica"
    OFFLINE = "offline"  # anuncio: la PC se quedó sin internet
    THINKING = "pensando"
    ASLEEP = "dormida"
    OUT_OF_BREATH = "sin_aliento"
    ANNOYED = "molesta"
    ANNOYED_CRITICAL = "molesta_critica"
    HOT = "acalorada"
    HOT_CRITICAL = "acalorada_critica"
    OVERWHELMED = "agobiada"
    FOCUS = "focus"  # pomodoro
    BREAK = "descanso"
    CONTENT = "contenta"  # reacción a una caricia
    CONTENT_CRITICAL = "contenta_critica"  # festejo: un commit o un proyecto terminado

    @property
    def label(self) -> str:
        text = self.value.replace("_critica", " (crítica)").replace("_musica", " (música)")
        return text.replace("_", " ").capitalize()


# Reacciones momentáneas: se muestran encima del estado de fondo.
REACTIONS = (Mood.OFFLINE, Mood.CONTENT, Mood.CONTENT_CRITICAL)


@dataclass(frozen=True)
class Diagnosis:
    mood: Mood
    reason: str = ""


class MoodEngine:
    """Decide el estado a partir de los sensores.

    Guarda memoria entre lecturas para no parpadear: una vez superado un umbral, el valor tiene
    que bajar MARGIN puntos (o grados) por debajo para que se considere resuelto.
    """

    MARGIN = 3
    CUT_SECONDS = 15  # cuánto dura "sin aliento"
    MUSIC_SECONDS = 5  # silencio que se tolera, para no cambiar de estado entre canciones

    def __init__(self, thresholds: Umbrales, abilities: Capacidades | None = None):
        self.configure(thresholds, abilities or Capacidades())
        self._active: set[str] = set()
        self._cpu_busy_since: float | None = None
        self._cut_at: float | None = None
        self._music_at: float | None = None
        self._chatting = False
        self.pomodoro: Mood | None = None  # FOCUS o BREAK, si hay uno en marcha

    def chat_started(self) -> None:
        self._chatting, self._cut_at = True, None

    def chat_finished(self, cut_off: bool, now: float) -> None:
        self._chatting, self._cut_at = False, now if cut_off else None

    def configure(self, thresholds: Umbrales, abilities: Capacidades) -> None:
        self._t = thresholds
        self._can = abilities

    def update(self, s: Snapshot, now: float) -> Diagnosis:
        """`now`: segundos de un reloj monótono."""
        t, can = self._t, self._can
        # Se evalúan todos siempre, aunque gane uno, para que cada uno conserve su memoria.
        gpu, cpu = s.gpu.temp_c, s.cpu_temp.temp_c
        gpu_critical = self._over("gpu_critical", gpu, t.gpu_temp_critica)
        cpu_critical = self._over("cpu_critical", cpu, t.cpu_temp_critica)
        gpu_hot = self._over("gpu_hot", gpu, t.gpu_temp_alta)
        cpu_hot = self._over("cpu_hot", cpu, t.cpu_temp_alta)
        vram = self._over("vram", s.gpu.vram_pct, t.vram_alta)
        ram = self._over("ram", s.system.ram_pct, t.carga_alta)
        cpu_load = self._sustained_cpu(s.system.cpu_pct, now)
        context = s.runner.context_pct if s.ollama.models else None
        context_critical = self._over("context_critical", context, t.contexto_critico)
        context_high = self._over("context_high", context, t.contexto_alto)

        def first(
            enabled: bool, mood: Mood, *candidates: tuple[bool, str]
        ) -> Diagnosis | None:
            if not enabled:
                return None
            return next((Diagnosis(mood, reason) for over, reason in candidates if over), None)

        generating = s.runner.generating is True
        music = self._hears_music(s.music.playing, now)

        gpu_text, cpu_text = f"GPU a {gpu or 0:.0f} °C", f"CPU a {cpu or 0:.0f} °C"
        context_text = f"Contexto al {context or 0:.0f} %"
        return (
            first(
                can.reaccion_calor,
                Mood.HOT_CRITICAL,
                (gpu_critical, gpu_text),
                (cpu_critical, cpu_text),
            )
            or first(can.reaccion_calor, Mood.HOT, (gpu_hot, gpu_text), (cpu_hot, cpu_text))
            or first(
                can.reaccion_sobrecarga,
                Mood.OVERWHELMED,
                (ram, f"RAM al {s.system.ram_pct:.0f} %"),
                (vram, f"VRAM al {s.gpu.vram_pct or 0:.0f} %"),
                (cpu_load, f"CPU al {s.system.cpu_pct:.0f} %"),
            )
            or first(
                can.reaccion_contexto, Mood.ANNOYED_CRITICAL, (context_critical, context_text)
            )
            or first(can.reaccion_contexto, Mood.ANNOYED, (context_high, context_text))
            or first(
                can.reaccion_corte,
                Mood.OUT_OF_BREATH,
                (
                    self._cut_at is not None and now - self._cut_at < self.CUT_SECONDS,
                    "La respuesta llegó al límite",
                ),
            )
            # Solo le ganan los avisos importantes.
            or (Diagnosis(self.pomodoro) if self.pomodoro else None)
            # Antes que dormida: mientras carga el modelo, Ollama todavía no lo lista.
            or first(can.reaccion_pensar, Mood.THINKING, (self._chatting, ""))
            # También antes que dormida: con Ollama apagado, si no, no se vería nunca.
            or first(
                can.vigilar_musica and not (can.reaccion_pensar and generating),
                Mood.NORMAL_MUSIC,
                (music, "Suena música"),
            )
            or first(
                can.reaccion_dormir and s.ollama.error != DISABLED,
                Mood.ASLEEP,
                (s.ollama.error is not None, s.ollama.error or ""),
                (not s.ollama.models, "Sin modelo cargado"),
            )
            or first(can.reaccion_pensar, Mood.THINKING, (generating, ""))
            or Diagnosis(Mood.NORMAL)
        )

    def _over(self, key: str, value: float | None, threshold: float) -> bool:
        limit = threshold - self.MARGIN if key in self._active else threshold
        if value is not None and value >= limit:
            self._active.add(key)
            return True
        self._active.discard(key)
        return False

    def _hears_music(self, playing: bool | None, now: float) -> bool:
        if playing:
            self._music_at = now
        elif playing is None:
            self._music_at = None
        return self._music_at is not None and now - self._music_at < self.MUSIC_SECONDS

    def _sustained_cpu(self, pct: float, now: float) -> bool:
        if not self._over("cpu_load", pct, self._t.carga_alta):
            self._cpu_busy_since = None
            return False
        if self._cpu_busy_since is None:
            self._cpu_busy_since = now
        return now - self._cpu_busy_since >= self._t.cpu_sostenida_segundos


class OfflineWatcher:
    """Avisa una sola vez por cada corte de internet."""

    SECONDS = 5  # tiene que sostenerse, para ignorar los microcortes

    def __init__(self):
        self._since: float | None = None
        self._announced = False

    def update(self, online: bool | None, now: float) -> bool:
        """`now`: segundos de un reloj monótono. True cuando hay que anunciarlo."""
        if online is not False:
            self._since = None
            if online:  # si no se sabe, no cuenta como que volvió
                self._announced = False
            return False
        if self._since is None:
            self._since = now
        if self._announced or now - self._since < self.SECONDS:
            return False
        self._announced = True
        return True


@dataclass(frozen=True)
class Hog:
    """Un programa que está usando demasiado."""

    name: str
    resource: str  # "RAM" o "CPU"
    pct: float


class HogWatcher:
    """Avisa de los programas que usan demasiado, sin repetirse."""

    SECONDS = 20  # tiene que sostenerse: abrir algo pesado no cuenta
    AGAIN_SECONDS = 30 * 60  # si sigue igual, cada cuánto se insiste
    MARGIN = 5  # cuánto tiene que bajar para darlo por resuelto

    def __init__(self):
        self._since: dict[tuple[str, str], float] = {}
        self._warned: dict[tuple[str, str], float] = {}

    def update(self, apps: tuple[AppUsage, ...], thresholds: Umbrales, now: float) -> Hog | None:
        """`now`: segundos de un reloj monótono. Devuelve el peor que falte avisar, si hay."""
        since, hogs = {}, []
        for app in apps:
            for resource, pct, limit in (
                ("RAM", app.ram_pct, thresholds.programa_ram),
                ("CPU", app.cpu_pct, thresholds.programa_cpu),
            ):
                key = (app.name, resource)
                if pct is None or pct < limit - (self.MARGIN if key in self._since else 0):
                    continue
                since[key] = self._since.get(key, now)
                warned = self._warned.get(key)
                if now - since[key] >= self.SECONDS and (
                    warned is None or now - warned >= self.AGAIN_SECONDS
                ):
                    hogs.append(Hog(app.name, resource, pct))
        self._since = since
        self._warned = {key: at for key, at in self._warned.items() if key in since}
        if not hogs:
            return None
        worst = max(hogs, key=lambda hog: hog.pct)
        self._warned[worst.name, worst.resource] = now
        return worst
