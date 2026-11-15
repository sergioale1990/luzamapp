#!/bin/bash
# Se ejecuta DENTRO del contenedor sqlserver-proyecto (lo lanza importar-datos.sh).
set -e
SQLCMD=/opt/mssql-tools18/bin/sqlcmd
[ -x "$SQLCMD" ] || SQLCMD=/opt/mssql-tools/bin/sqlcmd
BAK=/var/opt/mssql/data/catalogo_luzam_migracion.bak
sql() { "$SQLCMD" -S localhost -U sa -P "$MSSQL_SA_PASSWORD" -C -b -Q "$1"; }

echo "Verificando el respaldo..."
sql "RESTORE VERIFYONLY FROM DISK = N'$BAK' WITH CHECKSUM"

echo "Restaurando catalogo_luzam (reemplaza la base actual)..."
sql "IF DB_ID('catalogo_luzam') IS NOT NULL ALTER DATABASE catalogo_luzam SET SINGLE_USER WITH ROLLBACK IMMEDIATE"
sql "RESTORE DATABASE catalogo_luzam FROM DISK = N'$BAK' WITH REPLACE, CHECKSUM"
sql "ALTER DATABASE catalogo_luzam SET MULTI_USER"

# El usuario catalogo_app viene en el respaldo ligado al login de la PC de
# origen. Hay que volver a ligarlo al login de ESTE servidor; si no, la
# aplicacion no puede entrar a la base aunque la contrasena sea correcta.
echo "Religando el usuario de aplicacion..."
sql "USE catalogo_luzam; IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'catalogo_app') AND EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'catalogo_app') ALTER USER catalogo_app WITH LOGIN = catalogo_app"

sql "SET NOCOUNT ON; USE catalogo_luzam; SELECT 'usuarios' AS tabla, COUNT(*) AS filas FROM dbo.usuarios UNION ALL SELECT 'productos', COUNT(*) FROM dbo.catalogo_productos UNION ALL SELECT 'lineas', COUNT(*) FROM dbo.catalogo_lineas"
rm -f "$BAK"
