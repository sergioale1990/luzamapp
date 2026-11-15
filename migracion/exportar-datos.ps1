# Exporta los datos de una instalacion en ESTA PC para llevarlos al servidor.
#
# Sirve para el proyecto nuevo (LUZAM_PRODUCCION) y tambien para el sistema
# anterior de listas de precios (listas-precios-luzam): la base es la misma y
# el servidor aplica solo las migraciones que falten al importar.
#
# Uso: abrir PowerShell EN LA CARPETA de la instalacion que tiene los datos
# (donde esta su docker-compose.yml) y ejecutar este archivo por su ruta:
#     cd D:\ProyectoListasPrecios\listas-precios-luzam
#     powershell -ExecutionPolicy Bypass -File D:\Projects\LUZAM_PRODUCCION\migracion\exportar-datos.ps1
#
# Crea "migracion-datos" dentro de LUZAM_PRODUCCION con:
#     catalogo_luzam.bak   respaldo de la base (usuarios, catalogo, orden...)
#     imagenes\            imagenes de productos
#     analitica\           solo si la instalacion tiene gestion y reportes
# No modifica los datos de esta PC.
$ErrorActionPreference = "Stop"
function Comprobar($mensaje) { if ($LASTEXITCODE -ne 0) { throw $mensaje } }

if (-not (Test-Path "docker-compose.yml")) { throw "Ejecuta este script desde la carpeta de la instalacion (donde esta docker-compose.yml)." }
$destino = Join-Path (Split-Path $PSScriptRoot -Parent) "migracion-datos"
if (Test-Path $destino) { Remove-Item -Recurse -Force $destino }
New-Item -ItemType Directory -Force -Path $destino | Out-Null
Write-Host "Instalacion de origen: $((Get-Location).Path)"

Write-Host "Iniciando la base y el servicio de catalogo de esta instalacion..."
docker compose up -d sqlserver-proyecto catalogo-service
Comprobar "No se pudieron iniciar los contenedores. Si otra instalacion esta usando los mismos puertos, detenla primero con 'docker compose stop' en su carpeta."

Write-Host "1/3 Respaldando la base catalogo_luzam..."
docker compose cp (Join-Path $PSScriptRoot "_respaldar.sh") sqlserver-proyecto:/tmp/_respaldar.sh
Comprobar "No se pudo copiar el script al contenedor."
docker compose exec -T sqlserver-proyecto bash /tmp/_respaldar.sh
Comprobar "Fallo el respaldo de la base."
docker compose cp sqlserver-proyecto:/var/opt/mssql/data/catalogo_luzam_migracion.bak (Join-Path $destino "catalogo_luzam.bak")
Comprobar "No se pudo copiar el respaldo."
docker compose exec -T sqlserver-proyecto rm -f /var/opt/mssql/data/catalogo_luzam_migracion.bak

Write-Host "2/3 Copiando imagenes de productos..."
docker compose cp catalogo-service:/data/imagenes (Join-Path $destino "imagenes")
Comprobar "No se pudieron copiar las imagenes."

$servicios = docker compose config --services
if ($servicios -contains "analitica-service") {
    Write-Host "3/3 Copiando datos de gestion y reportes..."
    docker compose up -d analitica-service
    docker compose cp analitica-service:/data (Join-Path $destino "analitica")
    Comprobar "No se pudieron copiar los datos de analitica."
    $temporales = Join-Path $destino "analitica/exportaciones"
    if (Test-Path $temporales) { Remove-Item -Recurse -Force $temporales }
} else {
    Write-Host "3/3 Esta instalacion no tiene gestion y reportes: no hay nada mas que copiar."
}

Write-Host ""
$bak = Get-Item (Join-Path $destino "catalogo_luzam.bak")
$imagenes = (Get-ChildItem (Join-Path $destino "imagenes") -Recurse -File -ErrorAction SilentlyContinue | Measure-Object).Count
Write-Host ("Listo. Respaldo: {0} MB   Imagenes: {1} archivos" -f [math]::Round($bak.Length / 1MB, 1), $imagenes)
Write-Host "Revisa arriba que las cantidades de usuarios y productos sean las esperadas."
Write-Host "Luego copia al servidor las carpetas 'migracion' y 'migracion-datos' (dentro de la"
Write-Host "carpeta del proyecto) y alli ejecuta:  bash migracion/importar-datos.sh"
