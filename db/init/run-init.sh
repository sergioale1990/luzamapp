#!/usr/bin/env bash
set -e

SQLCMD=/opt/mssql-tools18/bin/sqlcmd
if [ ! -x "$SQLCMD" ]; then
  SQLCMD=/opt/mssql-tools/bin/sqlcmd
fi

echo "Esperando a que SQL Server acepte conexiones..."
until $SQLCMD -S "$CATALOGO_DB_HOST" -U sa -P "$MSSQL_SA_PASSWORD" -Q "SELECT 1" -C > /dev/null 2>&1; do
  sleep 3
done

echo "Aplicando esquema inicial..."
$SQLCMD -S "$CATALOGO_DB_HOST" -U sa -P "$MSSQL_SA_PASSWORD" -C -i /docker-entrypoint-initdb.d/001_schema_catalogo.sql

echo "Aplicando migraciones (stock, fase 2)..."
$SQLCMD -S "$CATALOGO_DB_HOST" -U sa -P "$MSSQL_SA_PASSWORD" -C -i /docker-entrypoint-initdb.d/003_agregar_stock.sql

echo "Aplicando migraciones (orden de grupos/subgrupos)..."
$SQLCMD -S "$CATALOGO_DB_HOST" -U sa -P "$MSSQL_SA_PASSWORD" -C -i /docker-entrypoint-initdb.d/004_orden_grupos_subgrupos.sql

echo "Aplicando migraciones (orden de grupos/subgrupos por linea)..."
$SQLCMD -S "$CATALOGO_DB_HOST" -U sa -P "$MSSQL_SA_PASSWORD" -C -i /docker-entrypoint-initdb.d/005_orden_por_linea.sql

echo "Aplicando migraciones (roles ADMIN / VENTAS / GERENCIA)..."
$SQLCMD -S "$CATALOGO_DB_HOST" -U sa -P "$MSSQL_SA_PASSWORD" -C -i /docker-entrypoint-initdb.d/006_roles.sql

echo "Aplicando migraciones (cartera y resumen de distribuidores)..."
$SQLCMD -S "$CATALOGO_DB_HOST" -U sa -P "$MSSQL_SA_PASSWORD" -C -i /docker-entrypoint-initdb.d/007_distribuidores.sql

echo "Aplicando migraciones (nombres de vendedores)..."
$SQLCMD -S "$CATALOGO_DB_HOST" -U sa -P "$MSSQL_SA_PASSWORD" -C -i /docker-entrypoint-initdb.d/008_vendedores.sql

echo "Creando usuario de aplicacion catalogo_app (si no existe)..."
$SQLCMD -S "$CATALOGO_DB_HOST" -U sa -P "$MSSQL_SA_PASSWORD" -C -v CatalogoAppPassword="$CATALOGO_DB_PASSWORD" \
  -i /docker-entrypoint-initdb.d/002_crear_usuario_app.sql

echo "Inicializacion completa."
