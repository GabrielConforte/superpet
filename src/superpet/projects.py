"""Commits nuevos en los proyectos del usuario.

Se leen del registro que Git deja en cada proyecto (.git/logs/HEAD): no hace falta tener Git a
mano, ni instalar nada en los proyectos, y no se escribe en ellos.
"""

import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

RESCAN_SECONDS = 60  # cada cuánto se buscan proyectos nuevos
MAX_DEPTH = 4
MAX_FOLDERS = 5000  # por si se elige una carpeta enorme, como el disco entero
RECENT_SECONDS = 2 * RESCAN_SECONDS  # primer commit de un proyecto recién creado
_SKIP = {"node_modules", "venv", "__pycache__", "site-packages"}
# "commit (amend)", "pull", "rebase", "checkout" y demás no cuentan como algo nuevo.
_ENTRY = re.compile(
    r"> (?P<time>\d+) [+-]\d{4}\t"
    r"(?:commit(?: \((?:initial|merge)\))?: (?P<message>.*)|merge (?P<branch>[^:]+): .*)$"
)


@dataclass(frozen=True)
class Commit:
    project: str
    message: str


class CommitWatcher:
    def __init__(self, folder: str = "") -> None:
        self._folder = ""
        self._logs: dict[Path, tuple[str, int]] = {}  # registro -> proyecto y tamaño ya leído
        self._scanned_at = float("-inf")
        self._first_scan = True
        self.configure(folder)

    def configure(self, folder: str) -> None:
        if folder != self._folder:
            self._folder = folder
            self._logs.clear()
            self._scanned_at, self._first_scan = float("-inf"), True

    def check(self) -> Commit | None:
        """El commit más nuevo desde la última vez, si hubo. Lo anterior a abrir no cuenta."""
        if not self._folder:
            return None
        found = None
        if time.monotonic() - self._scanned_at >= RESCAN_SECONDS:
            found = self._scan()
            self._scanned_at, self._first_scan = time.monotonic(), False
        for log, (project, seen) in list(self._logs.items()):
            try:
                size = log.stat().st_size
                if size == seen:
                    continue
                self._logs[log] = (project, size)
                # Si se achicó, Git lo recortó: no hay nada nuevo que contar.
                if size > seen:
                    found = _last_commit(log, seen, project) or found
            except OSError:  # se borró, o Git lo está escribiendo
                continue
        return found

    def _scan(self) -> Commit | None:
        found = None
        for log, project in find_logs(Path(self._folder)):
            if log in self._logs:
                continue
            try:
                self._logs[log] = (project, log.stat().st_size)
                if not self._first_scan:
                    since = time.time() - RECENT_SECONDS
                    found = _last_commit(log, 0, project, since) or found
            except OSError:
                continue
        return found


def find_logs(folder: Path):
    """Registro y nombre de cada proyecto Git dentro de `folder`, o de ella misma."""
    pending, visited = [(folder, 0)], 0
    while pending and visited < MAX_FOLDERS:
        current, depth = pending.pop(0)
        visited += 1
        git = current / ".git"
        try:
            if git.is_file():  # copia de trabajo adicional: apunta a la carpeta real
                target = git.read_text(encoding="utf-8").removeprefix("gitdir:").strip()
                git = current / target
            if git.is_dir():
                yield git / "logs" / "HEAD", current.name
                continue
            if depth == MAX_DEPTH:
                continue
            with os.scandir(current) as entries:
                pending += [
                    (Path(entry.path), depth + 1)
                    for entry in entries
                    if entry.is_dir(follow_symlinks=False)
                    and not entry.name.startswith((".", "$"))
                    and entry.name not in _SKIP
                ]
        except (OSError, UnicodeDecodeError):  # sin permiso: se sigue con las demás
            continue


def _last_commit(log: Path, start: int, project: str, since: float = 0) -> Commit | None:
    with log.open("rb") as file:
        file.seek(start)
        lines = file.read().decode("utf-8", errors="replace").split("\n")
    for line in reversed(lines):
        match = _ENTRY.search(line)
        if match and int(match["time"]) >= since:
            branch = match["branch"]
            return Commit(project, f"fusión de {branch}" if branch else match["message"].strip())
    return None
