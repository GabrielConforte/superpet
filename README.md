# SuperPet

Mascota virtual de escritorio que refleja el estado de tu IA local (Ollama) y de tu PC.
Funciona sin internet una vez instalada.

## Requisitos

- Windows 11
- Placa NVIDIA con su driver
- [Ollama](https://ollama.com)
- Opcional: [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor),
  para la temperatura de la CPU. Abrilo como administrador y activá
  *Options > Remote Web Server > Run*, sin contraseña. Si te pide elegir una interfaz, usá
  `127.0.0.1`: así los datos no quedan visibles para el resto de tu red.

Si falta alguno, SuperPet funciona igual y muestra ese dato como "no disponible".

## Descargar

1. Entrá con tu cuenta de GitHub a
   [Actions](https://github.com/GabrielConforte/superpet/actions/workflows/windows.yml) y abrí la
   corrida más reciente que tenga tilde verde.
2. Abajo de todo, en *Artifacts*, descargá **SuperPet** y descomprimilo.
3. Abrí `SuperPet.exe`.

El archivo no está firmado, así que Windows puede mostrar "Windows protegió su PC": *Más
información > Ejecutar de todas formas*. Las descargas vencen a los 90 días.

## Instalar desde el código

Hace falta [Python](https://www.python.org/downloads/) 3.11 o superior. En PowerShell, en la carpeta
del proyecto:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -e .
```

## Uso

```powershell
.venv\Scripts\python -m superpet
```

- **Arrastrala** para moverla y **hacele clic** para abrir o cerrar los medidores.
- **Acariciala** pasando el mouse de un lado a otro sobre ella, sin apretar.
- **Clic derecho** para el menú, con el panel de control.
- **Ícono en la bandeja**, junto al reloj: clic para ocultarla o mostrarla.

Recuerda dónde la dejaste. Para que se abra sola con Windows, activalo en *Panel de control >
Capacidades*.

| Estado | Cuándo |
|---|---|
| Acalorada | GPU a 80 °C o CPU a 85 °C (crítica: 87 y 95) |
| Agobiada | RAM al 90 %, VRAM al 95 % o CPU al 90 % durante 10 segundos |
| Molesta | Contexto usado al 80 % (crítica: 95 %) |
| Sin aliento | Una respuesta del chat llegó al límite de tokens |
| Pensando | El modelo está generando |
| Dormida | Ollama apagado o sin modelo cargado |
| Normal | Todo en orden |
| Contenta | Al acariciarla |
| Contenta (crítica) | Hiciste un commit o terminaste un proyecto |

Para ver todas las animaciones sin esperar a que pasen:

```powershell
.venv\Scripts\python -m superpet --demo
```

## Festejos

En *Panel de control > Capacidades* elegí la carpeta donde tenés tus proyectos con Git: la mascota
festeja cada commit o fusión nueva. Solo lee el registro de Git de tu PC; no escribe nada. Si están
repartidos, elegí una carpeta que los contenga a todos (busca hasta cuatro niveles).

Para festejar el cierre de un proyecto: *clic derecho > ¡Terminé un proyecto!*

## Chat

*Clic derecho > Chatear*. Usa los modelos que ya tenés en Ollama. Al terminar cada respuesta muestra
los tokens usados y la velocidad. La conversación no se guarda: se borra al cerrar SuperPet.

El largo máximo de las respuestas y las instrucciones para el modelo están en *Panel de control >
Chat*.

## Lo que dice

La mascota habla de lo que está pasando, con los datos reales: «GPU a 84 °C. ¿Abrimos una ventana?».
En el chat cita tu pregunta mientras piensa y, al terminar, el modelo escribe un comentario sobre el
tema. De lo que hacés en otras apps solo conoce los números, porque Ollama no muestra el texto.

En *Panel de control > Capacidades* se elige su personalidad o se vuelve a las frases fijas. Con el
chat en uso, el globito muestra parte de tu pregunta: tenelo en cuenta si compartís pantalla.

## Personalizarla

*Clic derecho > Panel de control*. Los cambios se ven y se guardan solos.

- **Apariencia:** mascota (*Gato de puntitos*, la inicial, o *Gato*), tamaño, opacidad y velocidad.
- **Animaciones:** por cada estado, la frase, el color y los cuadros. *Usar imágenes...* acepta un
  GIF o WebP animado, o varios PNG a la vez, que se muestran por orden de nombre. Conviene que
  tengan fondo transparente.
- **Capacidades:** qué vigila y a qué reacciona.
- **Umbrales:** desde qué valores reacciona.

La mascota original no se modifica: al editarla se crea una copia en
`%APPDATA%\SuperPet\mascotas`. Para compartir una, pasá su carpeta; para usar la de otra persona,
ponela ahí y elegila en Apariencia.

El efecto neón del *Gato de puntitos* es la línea `neon` de cada estado en su `mascota.toml`: es el
segundo color del degradado. Sin esa línea, el estado queda de un solo color.

## Consola

Los sensores, en texto (solo instalando desde el código):

```powershell
.venv\Scripts\python -m superpet --datos
```

Se actualiza cada 2 segundos; se sale con Ctrl+C. Con `--una-vez` hace una sola lectura.

Las direcciones de Ollama y LibreHardwareMonitor se cambian a mano: copiá `config.example.toml` a
`%APPDATA%\SuperPet\config.toml`.

## Si algo falla

Los errores del `.exe` quedan en `%APPDATA%\SuperPet\superpet.log`.

## Licencias de terceros

El `.exe` incluye [Qt y PySide6](https://doc.qt.io/qtforpython-6/licenses.html) (LGPLv3), Python,
psutil, tomlkit y nvidia-ml-py.
