# SuperPet

Mascota virtual de escritorio que refleja el estado de tu IA local (Ollama) y de tu PC.
Funciona sin internet una vez instalada.

**Estado:** etapa 2 de 6. La mascota ya flota en el escritorio en modo demo, y los sensores se ven
en la consola. En la etapa 3 se conectan entre sí.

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

La mascota, recorriendo todos sus estados (todavía no refleja datos reales):

```powershell
.venv\Scripts\python -m superpet --demo
```

- **Arrastrala** para moverla y **hacele clic** para que hable.
- **Acariciala** pasando el mouse de un lado a otro sobre ella, sin apretar.
- **Clic derecho** para elegir un estado o salir.

Los sensores, en la consola:

```powershell
.venv\Scripts\python -m superpet --datos
```

Se actualiza cada 2 segundos; se sale con Ctrl+C. Con `--una-vez` hace una sola lectura.

Para cambiar umbrales o direcciones, copiá `config.example.toml` a
`%APPDATA%\SuperPet\config.toml`.
