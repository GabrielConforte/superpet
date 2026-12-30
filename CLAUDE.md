# SuperPet

Mascota de escritorio (Windows 11) que refleja el estado de Ollama y de la PC. Offline.

## Comandos

```
python -m pip install -e ".[dev]"      # instalar (en Windows: .venv\Scripts\python)
python -m superpet --demo              # mascota recorriendo sus estados, sin sensores
python -m superpet --datos             # sensores en consola; --una-vez para una sola lectura
python -m pytest                       # tests
python -m ruff check .                 # lint
```

## Forma de trabajo

- Avanzar por etapas; cada una se puede probar. Esperar el OK del usuario antes de la siguiente.
- Ante algo ambiguo, preguntar en vez de asumir.
- GPU, Ollama y la ventana en Windows solo las puede probar el usuario en su PC.

## Etapas

1. **Base y sensores** (hecha): configuración y datos en consola.
2. **Mascota ASCII flotante** (hecha): todas las animaciones y `--demo`.
3. Conexión real: estados con datos en vivo y medidores.
4. Panel de control: Apariencia, Animaciones, Capacidades, Umbrales; carga de imágenes.
5. Tokens y chat: chat con el modelo y proxy opcional.
6. Cierre: `.exe`, bandeja del sistema, inicio opcional con Windows.

## Decisiones

- **Python + PySide6** (solo `PySide6-Essentials`): liviano y con acceso directo a NVML.
- **Mascota:** gato ASCII. Cada mascota es una carpeta con `mascota.toml` y, por estado, un `.txt`
  de cuadros o imágenes (PNG, GIF, WebP, secuencia). Los estados sin imagen siguen en ASCII.
  La original no se modifica: editarla crea una copia.
- **Estados, de mayor a menor prioridad:** acalorada (temperatura de GPU o CPU), agobiada (RAM,
  VRAM o CPU sostenida), molesta (contexto: 80 % / 95 %), sin aliento (respuesta cortada por
  límite de salida), pensando, dormida, contenta.
- **Tokens:** Ollama los informa solo a quien hizo el pedido. Para ver los de otras apps habrá un
  proxy local (11435 -> 11434), desactivado por defecto y sin guardar conversaciones.
- **Temperatura de CPU:** vía el servidor web de LibreHardwareMonitor, opcional, porque leerla en
  Windows requiere un driver con permisos de administrador.

## Convenciones

- Los valores de `Mood` (`mood.py`) son también el nombre del `.txt` y de la sección en
  `mascota.toml`. Estado nuevo: agregarlo ahí y en `mascotas/gato-ascii/` (hay test).
- Cuadros ASCII separados por una línea `---` y alineados abajo; las líneas vacías cuentan.
- `ui/` es lo único que importa Qt; el resto se puede usar y probar sin interfaz.
- Código en inglés; textos al usuario, comentarios, documentación y claves de configuración en
  español (rioplatense).
- Un dato que no se puede leer es `None` y se muestra "no disponible". Nunca inventar un valor.
- Un sensor no lanza excepciones por fallas esperables: devuelve la lectura con `error`.
- `Monitor.read()` bloquea (hasta unos 2 s): la interfaz tiene que llamarlo desde otro hilo.
- Direcciones locales con `127.0.0.1`, no `localhost` (en Windows puede demorar cada consulta).
- `config.example.toml` tiene que coincidir con los valores por defecto de `config.py` (hay test).
