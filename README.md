# SuperPet

Mascota virtual de escritorio que refleja el estado de tu IA local (Ollama) y de tu PC.
Funciona sin internet una vez instalada.

**Estado:** etapa 3 de 6. La mascota flota en el escritorio y reacciona a los datos reales. Falta el
panel de control, el chat y el ejecutable.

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
- **Clic derecho** para el menú.

| Estado | Cuándo |
|---|---|
| Acalorada | GPU a 80 °C o CPU a 85 °C (crítica: 87 y 95) |
| Agobiada | RAM al 90 %, VRAM al 95 % o CPU al 90 % durante 10 segundos |
| Molesta | Contexto usado al 80 % (crítica: 95 %) |
| Pensando | El modelo está generando |
| Dormida | Ollama apagado o sin modelo cargado |
| Normal | Todo en orden |
| Contenta | Al acariciarla |

Para ver todas las animaciones sin esperar a que pasen:

```powershell
.venv\Scripts\python -m superpet --demo
```

Los sensores, en la consola:

```powershell
.venv\Scripts\python -m superpet --datos
```

Se actualiza cada 2 segundos; se sale con Ctrl+C. Con `--una-vez` hace una sola lectura.

Para cambiar umbrales o direcciones, copiá `config.example.toml` a
`%APPDATA%\SuperPet\config.toml`.
