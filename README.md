# SuperPet

Mascota virtual de escritorio que refleja el estado de tu IA local (Ollama) y de tu PC.
Funciona sin internet una vez instalada: [no se conecta a nada fuera de tu PC](#sin-internet).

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
- **Triple clic** para iniciar un pomodoro.
- **Acariciala** pasando el mouse de un lado a otro sobre la cabeza, sin apretar.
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
| Normal (música) | Hay algo sonando: se pone auriculares |
| Offline | La PC se quedó sin internet: lo anuncia unos segundos con un cartel |
| Focus y Descanso | Hay un pomodoro en marcha |
| Contenta | Al acariciarla |
| Contenta (crítica) | Hiciste un commit o terminaste un proyecto |

Para ver todas las animaciones sin esperar a que pasen:

```powershell
.venv\Scripts\python -m superpet --demo
```

## Pomodoro

Triple clic en la mascota: 25 minutos de focus y después 5 de descanso, con la cuenta regresiva en el
letrero. Otro triple clic lo pausa o lo sigue; para terminarlo, clic derecho. El descanso arranca
solo, pero el focus siguiente espera tu triple clic.

Durante el focus, los avisos de disco y de programas se guardan para el descanso. Si pasa algo
importante, como mucho calor, la mascota lo muestra igual y el reloj sigue. Los minutos se cambian en
*Panel de control > Pomodoro*.

## Música

Cuando suena algo en tu PC, la mascota se pone auriculares y un letrero LED muestra la canción y el
artista. Usa lo mismo que los controles multimedia de Windows: sirve con Spotify, el navegador y casi
cualquier reproductor. No escucha el audio, y el título solo se muestra: no se guarda ni se le pasa
al modelo. Un video del navegador también cuenta, porque los navegadores suelen presentarlo como
música.

En *Panel de control > Capacidades* se apaga todo (*Música*) o solo el letrero (*Letrero LED*).

## Programas que ocupan mucho

Si un solo programa usa más del 30 % de la RAM o del 50 % de la CPU durante 20 segundos, la mascota
avisa: «Google Chrome está ocupando el 45 % de la RAM. Yo lo apagaría.». Suma todos los procesos de
cada programa, y si sigue igual insiste a la media hora. Solo avisa: nunca cierra nada. No cuenta a
Windows ni a Ollama.

Los límites están en *Panel de control > Umbrales*, y se apaga en *Capacidades > Programas*.

## Prioridad para el modelo

Si lo activás en *Panel de control > Capacidades*, acariciarla le da al modelo de Ollama prioridad
de CPU alta durante 10 minutos; después, o al cerrar SuperPet, vuelve a la que tenía. Otra caricia
empieza a contar de nuevo. Ayuda cuando otros programas ocupan la CPU; si el modelo entra entero en
la GPU casi no se nota. Mientras dura, el resto de la PC puede andar más lento.

## Otros avisos

- **Modelo que no entra en la GPU:** dice qué parte quedó en la RAM, que es lo que lo hace lento. Una
  vez por día por modelo.
- **Poco espacio en disco:** cuando quedan menos de 15 GB en un disco interno.
- **Programa que crece sin parar:** si en media hora o más su memoria se duplicó, subió al menos
  1,5 GB y nunca bajó.

Se apagan en *Panel de control > Capacidades*; el espacio en disco se ajusta en *Umbrales*.

## Festejos

En *Panel de control > Capacidades* elegí la carpeta donde tenés tus proyectos con Git: la mascota
festeja cada commit o fusión nueva. Solo lee el registro de Git de tu PC; no escribe nada. Si están
repartidos, elegí una carpeta que los contenga a todos (busca hasta cuatro niveles).

Para festejar el cierre de un proyecto: *clic derecho > ¡Terminé un proyecto!*

## Sin internet

SuperPet solo habla con programas de tu misma PC: Ollama y, si lo usás, LibreHardwareMonitor.

- No acepta direcciones de otras computadoras en la configuración, y corta cualquier conexión que
  intente salir de tu PC.
- No muestra los modelos "en la nube" de Ollama, porque con ellos el chat se enviaría a internet.
- No tiene telemetría ni busca actualizaciones.
- Para saber si la PC está sin internet se lo pregunta a Windows, sin conectarse a nada.

Ollama es un programa aparte y tiene sus propias conexiones. Para apagar sus funciones en la nube,
poné `"disable_ollama_cloud": true` en `server.json`, dentro de la carpeta `.ollama` de tu usuario,
y reinicialo.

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

El efecto neón es la línea `neon` de cada estado en su `mascota.toml`: es el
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
psutil, tomlkit, nvidia-ml-py y PyWinRT.
