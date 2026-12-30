"""Vista de los medidores en texto, para comprobar los sensores."""

from .config import Umbrales
from .meters import Level, build
from .sensors import Snapshot


def render(snapshot: Snapshot, thresholds: Umbrales) -> str:
    lines = []
    for meter in build(snapshot, thresholds):
        mark = "" if meter.level is Level.NORMAL else f"  [{meter.level.value}]"
        lines.append(f"{meter.label:<17}{meter.text}{mark}")
    return "\n".join(lines)
