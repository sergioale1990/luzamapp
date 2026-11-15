#!/bin/bash
# Se ejecuta DENTRO del contenedor sqlserver-proyecto (lo lanza exportar-datos.ps1).
set -e
SQLCMD=/opt/mssql-tools18/bin/sqlcmd
[ -x "$SQLCMD" ] || SQLCMD=/opt/mssql-tools/bin/sqlcmd
sql() { "$SQLCMD" -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -C -b "$@"; }

# El contenedor puede estar recien iniciado: esperar a que SQL Server responda.
for i in $(seq 1 40); do
  if sql -Q "SELECT 1" > /dev/null 2>&1; then break; fi
  [ "$i" = 40 ] && { echo "SQL Server no respondio."; exit 1; }
  sleep 3
done

sql -Q "BACKUP DATABASE catalogo_luzam TO DISK = N'/var/opt/mssql/data/catalogo_luzam_migracion.bak' WITH INIT, COPY_ONLY, CHECKSUM"
sql -Q "SET NOCOUNT ON; USE catalogo_luzam; SELECT 'usuarios' AS tabla, COUNT(*) AS filas FROM dbo.usuarios UNION ALL SELECT 'productos', COUNT(*) FROM dbo.catalogo_productos UNION ALL SELECT 'productos publicados', COUNT(*) FROM dbo.catalogo_productos WHERE publicado = 1 UNION ALL SELECT 'con imagen', COUNT(*) FROM dbo.catalogo_productos WHERE imagen_url IS NOT NULL"
