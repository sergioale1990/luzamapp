# Construye las imagenes en esta PC y las exporta para cargarlas en el NAS.
# Uso (PowerShell, dentro de la carpeta del proyecto, con Docker Desktop abierto):
#     .\exportar-imagenes.ps1
# Deja un archivo .tar por servicio en la carpeta "imagenes-nas".
$ErrorActionPreference = "Stop"
$servicios = "catalogo-service", "sync-service", "reportes-service", "analitica-service", "frontend"

Write-Host "Construyendo imagenes (la primera vez tarda varios minutos)..."
docker compose build
if ($LASTEXITCODE -ne 0) { throw "Fallo la construccion de las imagenes." }

New-Item -ItemType Directory -Force -Path "imagenes-nas" | Out-Null
foreach ($s in $servicios) {
    Write-Host "Exportando luzam/$s ..."
    docker save -o "imagenes-nas\luzam-$s.tar" "luzam/${s}:latest"
    if ($LASTEXITCODE -ne 0) { throw "No se pudo exportar luzam/$s." }
}
Write-Host ""
Write-Host "Listo. Copia la carpeta 'imagenes-nas' al NAS e importa cada .tar en"
Write-Host "Container Manager > Imagen > Accion > Importar > Agregar desde archivo."
Get-ChildItem "imagenes-nas" | Format-Table Name, @{n="MB";e={[math]::Round($_.Length/1MB)}}
