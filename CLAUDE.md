# SuperPet

Mascota de escritorio (Windows 11) que refleja el estado de Ollama y de la PC. Offline.

## Comandos

```
python -m pip install -e ".[dev]"      # instalar (en Windows: .venv\Scripts\python)
python -m superpet                     # mascota siguiendo a los sensores
python -m superpet --demo              # mascota recorriendo sus estados, sin sensores
python -m superpet --datos             # sensores en consola; --una-vez para una sola lectura
python -m pytest                       # tests
python -m ruff check .                 # lint
python packaging/build.py              # dist/SuperPet.exe, solo en Windows (extra ".[build]")
```

## Forma de trabajo

- Avanzar por etapas; cada una se puede probar. Esperar el OK del usuario antes de la siguiente.
- Ante algo ambiguo, preguntar en vez de asumir.
- GitHub Actions (`.github/workflows/windows.yml`) corre los tests en Windows en cada push, arma el
  `.exe`, lo abre (`packaging/smoke_test.ps1`) y guarda una captura. Mirarla después de cada cambio.
- GPU, Ollama y la ventana en Windows solo las puede probar el usuario en su PC.

## Etapas

1. **Base y sensores** (hecha): configuración y datos en consola.
2. **Mascota ASCII flotante** (hecha): todas las animaciones y `--demo`.
3. **Conexión real** (hecha): estados con datos en vivo y medidores.
4. **Panel de control** (hecha): Apariencia, Animaciones, Capacidades, Umbrales; imágenes.
5. **Tokens y chat** (hecha): chat con el modelo y "sin aliento".
6. **Cierre** (hecha): `.exe`, bandeja, inicio opcional con Windows, posición recordada.

## Decisiones

- **Python + PySide6** (solo `PySide6-Essentials`): liviano y con acceso directo a NVML.
- **Caras del gato** (elegidas por el usuario; hay test): normal `o o`, contenta `UwU`, pensando
  `o O` -> `O o`, sin aliento `ToT´`, molesta `> <` y crítica `>O<`, acalorada `0.0`, agobiada `0 0`,
  dormida `- -`, contenta crítica `^w^` (propuesta, sin confirmar por el usuario). Sin bigotes en el
  gato de letras. El punto de la nariz va solo con la boca abierta aparte (acalorada): sin ella
  parecía una boca, y el usuario pidió sacarlo de los dos gatos.
- **Mascota:** gato ASCII. Cada mascota es una carpeta con `mascota.toml` y, por estado, un `.txt`
  de cuadros o imágenes (PNG, GIF, WebP, secuencia). Los estados sin imagen siguen en ASCII.
  La original no se modifica: editarla crea una copia en `%APPDATA%\SuperPet\mascotas`. El ASCII
  no se borra al poner imágenes, para poder volver.
- **Gato de puntitos** (`mascotas/gato-puntos`): mascota inicial, a partir de un dibujo Braille del
  usuario: conserva su silueta y las caras elegidas. En `normal` tiene los dos ojos abiertos con
  pupila vertical, pestañea, flota y guiña al azar (`al_azar`), sin adornos ni circuitos (pedido
  del usuario). Estilo cyberpunk:
  `neon` en `mascota.toml` da degradado, resplandor y un "glitch" al final de cada vuelta, más fuerte
  en los críticos (`cortes`). Los
  puntos los pinta `ui/animation.py`, no la fuente, que en Windows puede no traer Braille.
- **Neón en los dos gatos de fábrica** (pedido del usuario). En el de letras los colores oscuros
  van más claros, porque los trazos finos se pierden sobre fondos oscuros.
- **Panel de control:** los cambios se aplican y se guardan solos, sin botón Guardar. Escribe
  `config.toml` con `tomlkit`, para conservar los comentarios, y solo lo que difiere de fábrica.
- **Estados, de mayor a menor prioridad:** acalorada (temperatura de GPU o CPU), agobiada (RAM,
  VRAM o CPU sostenida 10 s), molesta (contexto: 80 % / 95 %), sin aliento (respuesta cortada por
  límite de salida), focus o descanso, pensando, normal con
  música, dormida, normal. "Contenta" es la reacción
  momentánea a una caricia, y "contenta (crítica)" el festejo de un logro (7 s, encima de todo).
- **Música** (`sensors/music.py`): se lee de los controles multimedia de Windows (paquetes `winrt-*`,
  solo en Windows), no del audio. El título se pide solo
  si el letrero está activado, y no se guarda, no va al registro ni al modelo. Se ignora lo declarado como video. La
  música le gana a "dormida": si no, casi no se vería, porque sin modelo cargado siempre duerme.
- **Letrero LED** (`ui/led_sign.py`): va debajo del cuerpo. La ventana reserva su lugar aunque no suene
  nada, para que la mascota no salte.
- **Offline** (`sensors/network.py`): se lo pregunta a Windows; SuperPet no hace ninguna conexión para
  comprobarlo. Es un anuncio de 8 s con cartel, una vez por
  corte, y después sigue el estado activo (pedido del usuario). Cara `¬ ¬` propuesta, sin confirmar por el usuario.
- **Programas que ocupan mucho** (`sensors/apps.py` y `HogWatcher` en `mood.py`): solo es una frase, no
  un estado, y nunca cierra nada. Suma los procesos por nombre, sin la memoria compartida. Ignora a
  Windows (cerrarlos sería un mal consejo) y a Ollama. Se mide cada 10 s porque es lento.
- **Avisos sueltos** (`alerts.py`, sin Qt): modelo partido entre GPU y RAM, poco disco y programa que
  crece sin parar. Son frases, no estados; `Live` las encola y las dice de a una. El consumo de VRAM
  por programa se descartó: en Windows, NVIDIA normalmente no lo informa.
- **Prioridad al acariciar** (`priority.py`, pedido del usuario): lo único que SuperPet modifica fuera
  de sus archivos, por eso viene apagado. Sube solo el proceso del modelo a "alta" (Ollama ya lo lanza
  "por encima de lo normal"), nunca a "tiempo real", y lo restaura a los 10 minutos, al apagarlo o al
  cerrar. La caricia vale solo sobre la cabeza (`cabeza` en `mascota.toml`).
- **Pomodoro** (`pomodoro.py`, sin Qt, y `ui/pomodoro_control.py`): triple clic, elegido por el usuario.
  Por eso un clic espera 0,3 s antes de abrir los medidores. El descanso arranca solo y el focus
  siguiente no, por si el usuario se levantó. En focus se guardan los avisos sueltos y el modelo no
  comenta. El letrero muestra el tiempo antes que la canción; dice `RELAX` porque `DESCANSO` no entra.
  Caras `ò ó` y `u u`.
- **Logros** (`projects.py`, sin Qt): los commits se detectan leyendo `.git/logs/HEAD` de los
  proyectos de la carpeta elegida, sin hooks ni escribir nada. Cuentan commits y fusiones; no
  `amend`, `pull` ni `rebase`. "Cerrar un proyecto" es una opción del menú: no se puede deducir.
- **Actividad y contexto usado:** se leen de `/slots` del proceso `llama-server` que lanza Ollama
  (`sensors/runner.py`), verificado con Ollama 0.40 en Linux. Sirve para cualquier app y no expone
  el texto. Es un detalle interno: si falta, la actividad se deduce por CPU y el contexto queda
  como no disponible. Reemplaza al proxy del plan original, que solo volvería como respaldo.
- **Sin internet** (pedido del usuario): `offline.py` corta toda conexión o búsqueda de nombre de
  Python que no sea a esta PC, y `config.py` rechaza esas direcciones. El chat oculta los modelos en
  la nube de Ollama (`remote_host`). De Qt, QtNetwork se usa solo para `QLocalServer`.
- **Chat:** `ollama_chat.py` es el cliente (sin Qt) y `ui/chat_window.py` la ventana. La conversación
  no se guarda en disco. El texto del modelo se muestra siempre plano: interpretarlo permitiría
  que cargue archivos o direcciones. "Sin aliento" dura 15 s y solo lo dispara este chat, porque
  Ollama informa el corte (`done_reason: length`) solo a quien hizo el pedido.
- **Frases según el contexto** (`phrases.py`, sin Qt, y `ui/speaker.py`): al instante sale una
  frase preparada con los datos reales; si se puede, después la reemplaza una del modelo.
  - El modelo solo comenta el chat propio (al terminar o con una caricia): Ollama no expone el
    texto de otras apps. Su pedido continúa la misma conversación para reutilizar lo ya leído, no
    queda en ella y se cancela si el usuario escribe.
  - No se pide si el modelo no está cargado, está ocupado, falta contexto o hay calor o sobrecarga.
  - Se descartan las frases con números (los inventaría), largas o cortadas.
  - Si el usuario cambió la frase de un estado, se respeta la suya.
- **`.exe`:** PyInstaller, un solo archivo, sin firmar. No tiene consola: los errores van a
  `%APPDATA%\SuperPet\superpet.log` y los de arranque se muestran en una ventana.
- **Releases:** una etiqueta `vX.Y.Z`, igual a la versión de `pyproject.toml`, hace que GitHub Actions
  publique el `.exe` después de pasar los tests. Es público: crear una solo si el usuario lo pide.
  Las sesiones en la nube no pueden subir etiquetas: la crea el usuario desde Releases en GitHub.
- **Una sola mascota a la vez** (`ui/single.py`), salvo `--demo`: abrir otra muestra la que ya está.
- **Inicio con Windows:** clave `Run` del registro del usuario (`autostart.py`), no `config.toml`.
- **VRAM:** umbral propio (95 %), porque Ollama la llena a propósito.
- **Temperatura de CPU:** vía el servidor web de LibreHardwareMonitor, opcional, porque leerla en
  Windows requiere un driver con permisos de administrador.

## Convenciones

- Los valores de `Mood` (`mood.py`) son también el nombre del `.txt` y de la sección en
  `mascota.toml`. Estado nuevo: agregarlo ahí y en cada carpeta de `mascotas/`
  (hay test).
- Cuadros ASCII separados por una línea `---` y alineados abajo; las líneas vacías cuentan.
- Los cambios pasan por `Settings` (configuración) y `Library` (mascota), en `ui/settings.py`; el
  resto escucha sus señales. Opción nueva en `config.py`: agregarla también al panel (hay test).
- Un sensor apagado por el usuario devuelve `error=DISABLED`: no se muestra ni cuenta como falla.
- Al probar a mano con hilos, usar un `QEventLoop` y no `QTest.qWait`: en esperas largas frena los
  demás hilos de Python y parece que la mascota no reacciona.
- `ui/` es lo único que importa Qt; el resto se puede usar y probar sin interfaz.
- Código en inglés; textos al usuario, comentarios, documentación y claves de configuración en
  español (rioplatense).
- Un dato que no se puede leer es `None` y se muestra "no disponible". Nunca inventar un valor.
- Un sensor no lanza excepciones por fallas esperables: devuelve la lectura con `error`.
- `Monitor.read()` bloquea (hasta unos 2 s): la interfaz tiene que llamarlo desde otro hilo.
- Direcciones locales con `127.0.0.1`, no `localhost` (en Windows puede demorar cada consulta).
- `config.example.toml` tiene que coincidir con los valores por defecto de `config.py` (hay test).
