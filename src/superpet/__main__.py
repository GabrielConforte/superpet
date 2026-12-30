"""Punto de entrada: python -m superpet"""

import argparse
import os
import sys
import time
from pathlib import Path

from . import config, console, offline
from .sensors import Monitor


def main(argv: list[str] | None = None) -> int:
    offline.block_internet()
    has_console = sys.stderr is not None
    if not has_console:
        _log_to_file()
    for stream in (sys.stdout, sys.stderr):
        # Una consola de Windows sin UTF-8 no tiene que cortar el programa.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(
        prog="superpet", description="Mascota virtual para tu IA local. Sin opciones, la abre."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="abre la mascota y recorre sus estados")
    mode.add_argument("--datos", action="store_true", help="muestra los sensores en la consola")
    parser.add_argument("--una-vez", action="store_true", help="con --datos: una lectura y termina")
    parser.add_argument("--config", type=Path, metavar="ARCHIVO", help="ruta de config.toml")
    args = parser.parse_args(argv)
    if args.una_vez and not args.datos:
        parser.error("--una-vez se usa junto con --datos")
    try:
        cfg = config.load(args.config)
    except config.ConfigError as e:
        print(f"Error de configuración: {e}", file=sys.stderr)
        if not has_console:
            from .ui import app

            app.show_error(f"Error de configuración: {e}")
        return 2
    if not args.datos:
        # Import tardío: --datos no necesita cargar Qt.
        from .ui import app

        return app.run(cfg, args.config or config.default_path(), demo=args.demo)
    try:
        show_readings(cfg, once=args.una_vez)
    except KeyboardInterrupt:
        pass
    return 0


def _log_to_file() -> None:
    """El .exe y pythonw no tienen consola: los errores van a superpet.log."""
    path = config.default_path().with_name("superpet.log")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        log = path.open("w", encoding="utf-8", buffering=1)
    except OSError:
        log = open(os.devnull, "w", encoding="utf-8")
    sys.stdout = sys.stderr = log


def show_readings(cfg: config.Config, once: bool) -> None:
    with Monitor(cfg) as monitor:
        while True:
            start = time.monotonic()
            text = console.render(monitor.read(), cfg.umbrales)
            if once:
                print(text)
                return
            print(f"--- {time.strftime('%H:%M:%S')} (Ctrl+C para salir) ---\n{text}\n", flush=True)
            time.sleep(max(0, cfg.general.intervalo_segundos - (time.monotonic() - start)))


if __name__ == "__main__":
    sys.exit(main())
