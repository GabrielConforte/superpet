# Abre dist\SuperPet.exe como lo haría una persona y comprueba que quede andando.
# Deja una captura de pantalla en dist\captura.png.
$ErrorActionPreference = "Stop"
$exe = "dist\SuperPet.exe"
$log = "$env:APPDATA\SuperPet\superpet.log"

function Get-Pet { @(Get-Process SuperPet -ErrorAction SilentlyContinue) }

Start-Process $exe
Start-Sleep 15
$running = (Get-Pet).Count
if ($running -eq 0) {
    if (Test-Path $log) { Get-Content $log }
    throw "SuperPet se cerró solo"
}

# Abrirlo de nuevo no tiene que dejar una segunda mascota.
$second = Start-Process $exe -PassThru
if (-not $second.WaitForExit(30000)) { throw "La segunda copia no se cerró" }
if ($second.ExitCode -ne 0) { throw "La segunda copia terminó con error $($second.ExitCode)" }
if ((Get-Pet).Count -ne $running) { throw "Quedaron dos mascotas abiertas" }

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$area = [System.Windows.Forms.SystemInformation]::VirtualScreen
$image = New-Object System.Drawing.Bitmap $area.Width, $area.Height
$graphics = [System.Drawing.Graphics]::FromImage($image)
$graphics.CopyFromScreen($area.Location, [System.Drawing.Point]::Empty, $area.Size)
$image.Save("$PWD\dist\captura.png")

Get-Pet | Stop-Process -Force
Start-Sleep 1
$errors = Get-Content $log -Raw
if ($errors) { throw "El registro tiene errores:`n$errors" }
"{0:N0} MB, sin errores" -f ((Get-Item $exe).Length / 1MB)
