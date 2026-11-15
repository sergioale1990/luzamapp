#!/bin/bash
# Importa en ESTE servidor los datos exportados desde la PC (carpeta migracion-datos).
# Uso, dentro de la carpeta del proyecto:
#     bash migracion/importar-datos.sh
#
# ATENCION: reemplaza los datos actuales de este servidor: usuarios, catalogo,
# imagenes y cartera de distribuidores (y, si el origen los trae, clasificacion
# de comparativos y bitacora). Si el respaldo viene del sistema anterior, la
# cartera vuelve a su carga inicial y el tablero se recarga solo desde el ERP.
# Antes de tocar nada guarda un respaldo de la base actual en respaldo-previo/.
set -euo pipefail

ORIGEN=migracion-datos
[ -f docker-compose.yml ] || { echo "Ejecuta este script desde la carpeta del proyecto."; exit 1; }
[ -f "$ORIGEN/catalogo_luzam.bak" ] || { echo "Falta $ORIGEN/catalogo_luzam.bak. Copia primero la carpeta $ORIGEN desde la PC."; exit 1; }

echo "Se van a REEMPLAZAR los datos de este servidor con los de $ORIGEN."
read -r -p "Escribe SI para continuar: " respuesta
[ "$respuesta" = "SI" ] || { echo "Cancelado. No se cambio nada."; exit 1; }

SQL="docker compose exec -T sqlserver-proyecto"
docker compose up -d sqlserver-proyecto
echo "Esperando a SQL Server..."
for i in $(seq 1 40); do
  if $SQL bash -c '/opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -C -Q "SELECT 1" > /dev/null 2>&1 || /opt/mssql-tools/bin/sqlcmd -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -Q "SELECT 1" > /dev/null 2>&1'; then break; fi
  [ "$i" = 40 ] && { echo "SQL Server no respondio."; exit 1; }
  sleep 3
done

echo "1/5 Deteniendo los servicios de la aplicacion..."
docker compose stop nginx frontend catalogo-service sync-service reportes-service analitica-service

echo "2/5 Guardando un respaldo de la base actual de este servidor..."
mkdir -p respaldo-previo
PREVIO="respaldo-previo/catalogo_luzam_$(date +%Y%m%d_%H%M%S).bak"
$SQL bash -c 'S=/opt/mssql-tools18/bin/sqlcmd; [ -x $S ] || S=/opt/mssql-tools/bin/sqlcmd; $S -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -C -b -Q "IF DB_ID(N'"'"'catalogo_luzam'"'"') IS NOT NULL BACKUP DATABASE catalogo_luzam TO DISK = N'"'"'/var/opt/mssql/data/previo.bak'"'"' WITH INIT, COPY_ONLY"'
if docker compose cp sqlserver-proyecto:/var/opt/mssql/data/previo.bak "$PREVIO" 2>/dev/null; then
  $SQL rm -f /var/opt/mssql/data/previo.bak
  echo "    Guardado en $PREVIO"
else
  echo "    (No habia base previa que respaldar.)"
fi

echo "3/5 Restaurando la base..."
sed -i 's/\r$//' migracion/_restaurar.sh
docker compose cp "$ORIGEN/catalogo_luzam.bak" sqlserver-proyecto:/var/opt/mssql/data/catalogo_luzam_migracion.bak
docker compose cp migracion/_restaurar.sh sqlserver-proyecto:/tmp/_restaurar.sh
docker compose exec -T -u root sqlserver-proyecto chmod 644 /var/opt/mssql/data/catalogo_luzam_migracion.bak
docker compose exec -T -u root sqlserver-proyecto bash /tmp/_restaurar.sh

echo "4/5 Copiando imagenes de productos y datos de gestion..."
if [ -d "$ORIGEN/imagenes" ]; then
  docker compose cp "$ORIGEN/imagenes/." catalogo-service:/data/imagenes/
  docker compose run --rm --no-deps --user root --entrypoint chown catalogo-service -R app:app /data/imagenes
fi
if [ -d "$ORIGEN/analitica" ]; then
  docker compose cp "$ORIGEN/analitica/." analitica-service:/data/
  docker compose run --rm --no-deps --user root --entrypoint chown analitica-service -R app:app /data
fi

echo "5/5 Aplicando las migraciones que le falten a la base importada e iniciando todo..."
# Si el respaldo viene del sistema anterior de listas de precios, aqui se
# agregan los roles nuevos (VENDEDOR pasa a VENTAS) y las tablas del tablero.
docker compose run --rm db-init
docker compose up -d
echo
echo "Migracion terminada. Entra con los usuarios y contrasenas que tenias en la PC."
echo "Si algo salio mal, la base anterior de este servidor quedo en respaldo-previo/."
