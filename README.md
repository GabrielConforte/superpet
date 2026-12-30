# SuperPet

Mascota virtual de escritorio que refleja el estado de tu IA local (Ollama) y de tu PC.
Funciona sin internet una vez instalada.

**Estado:** etapa 1 de 6. Por ahora lee los sensores y los muestra en la consola; la mascota
llega en la etapa 2.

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
.venv\Scripts\python -m superpet --datos
```

Se actualiza cada 2 segundos; se sale con Ctrl+C. Con `--una-vez` hace una sola lectura.

Para cambiar umbrales o direcciones, copiá `config.example.toml` a
`%APPDATA%\SuperPet\config.toml`.
