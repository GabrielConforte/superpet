"""Punto de entrada: python -m superpet"""

import argparse
import sys
import time
from pathlib import Path

from . import config, console, pets
from .sensors import Monitor


def main(argv: list[str] | None = None) -> int:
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
    if args.demo:
        return run_window(lambda app: app.run_demo())

    try:
        cfg = config.load(args.config)
    except config.ConfigError as e:
        print(f"Error de configuración: {e}", file=sys.stderr)
        return 2
    if not args.datos:
        return run_window(lambda app: app.run_live(cfg))
    try:
        show_readings(cfg, once=args.una_vez)
    except KeyboardInterrupt:
        pass
    return 0


def run_window(run) -> int:
    # Import tardío: --datos no necesita cargar Qt.
    from .ui import app

    try:
        return run(app)
    except pets.PetError as e:
        print(f"Error en la mascota: {e}", file=sys.stderr)
        return 2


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
