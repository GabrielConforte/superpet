"""Estados de ánimo de la mascota."""

from enum import StrEnum


class Mood(StrEnum):
    """El valor es el nombre del archivo de animación y de la sección en mascota.toml."""

    CONTENT = "contenta"
    THINKING = "pensando"
    ASLEEP = "dormida"
    OUT_OF_BREATH = "sin_aliento"
    ANNOYED = "molesta"
    ANNOYED_CRITICAL = "molesta_critica"
    HOT = "acalorada"
    HOT_CRITICAL = "acalorada_critica"
    OVERWHELMED = "agobiada"
    PETTED = "acariciada"

    @property
    def label(self) -> str:
        return self.value.replace("_critica", " (crítica)").replace("_", " ").capitalize()
