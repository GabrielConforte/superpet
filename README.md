# SuperPet

Mascota virtual de escritorio que refleja el estado de tu IA local (Ollama) y de tu PC.
Funciona sin internet una vez instalada.

**Estado:** etapa 5 de 6. La mascota flota en el escritorio, reacciona a los datos reales, se puede
personalizar y tiene chat. Falta el ejecutable.

## Requisitos

- Windows 11 y [Python](https://www.python.org/downloads/) 3.11 o superior
- Placa NVIDIA con su driver
- [Ollama](https://ollama.com)
- Opcional: [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor),
  para la temperatura de la CPU. Abrilo como administrador y activá
  *Options > Remote Web Server > Run*, sin contraseña. Si te pide elegir una interfaz, usá
  `127.0.0.1`: así los datos no quedan visibles para el resto de tu red.

Si falta alguno, SuperPet funciona igual y muestra ese dato como "no disponible".

## Instalación (PowerShell, en la carpeta del proyecto)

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

Para ver todas las animaciones sin esperar a que pasen:

```powershell
.venv\Scripts\python -m superpet --demo
```

## Chat

*Clic derecho > Chatear*. Usa los modelos que ya tenés en Ollama. Al terminar cada respuesta muestra
los tokens usados y la velocidad. La conversación no se guarda: se borra al cerrar SuperPet.

El largo máximo de las respuestas y las instrucciones para el modelo están en *Panel de control >
Chat*.

## Personalizarla

*Clic derecho > Panel de control*. Los cambios se ven y se guardan solos.

- **Apariencia:** mascota, tamaño, opacidad y velocidad.
- **Animaciones:** por cada estado, la frase, el color y los cuadros. *Usar imágenes...* acepta un
  GIF o WebP animado, o varios PNG a la vez, que se muestran por orden de nombre. Conviene que
  tengan fondo transparente.
- **Capacidades:** qué vigila y a qué reacciona.
- **Umbrales:** desde qué valores reacciona.

La mascota original no se modifica: al editarla se crea una copia en
`%APPDATA%\SuperPet\mascotas`. Para compartir una, pasá su carpeta; para usar la de otra persona,
ponela ahí y elegila en Apariencia.

## Consola

Los sensores, en texto:

```powershell
.venv\Scripts\python -m superpet --datos
```

Se actualiza cada 2 segundos; se sale con Ctrl+C. Con `--una-vez` hace una sola lectura.

Las direcciones de Ollama y LibreHardwareMonitor se cambian a mano: copiá `config.example.toml` a
`%APPDATA%\SuperPet\config.toml`.
