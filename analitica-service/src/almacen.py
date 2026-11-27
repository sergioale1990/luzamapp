"""Base propia del proyecto (catalogo_luzam), usada para la cartera de
distribuidores y el resumen del tablero.

En el servidor se conecta al SQL Server del proyecto (variables CATALOGO_DB_*).
Sin esas variables usa un archivo SQLite local con el mismo esquema: sirve para
desarrollo y para las pruebas automáticas. Por eso todo el SQL de los módulos
que usan esta conexión es deliberadamente simple (válido en ambos motores):
sin TOP/LIMIT, sin funciones de fecha y con parámetros "?".
"""
from decimal import Decimal
import os
import sqlite3

import config

sqlite3.register_adapter(Decimal, str)

# Mantener igual a db/init/007_distribuidores.sql.
ESQUEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS dist_asesores (
    id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL UNIQUE, sucursal TEXT NOT NULL,
    codigo_vendedor TEXT, activo INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS dist_distribuidores (
    codigo_cliente TEXT NOT NULL PRIMARY KEY, nombre TEXT NOT NULL, ciudad TEXT NOT NULL,
    asesor_id INTEGER NOT NULL REFERENCES dist_asesores(id), observacion TEXT,
    activo INTEGER NOT NULL DEFAULT 1, actualizado_en TEXT, actualizado_por TEXT);
CREATE TABLE IF NOT EXISTS dist_ventas_mes (
    mes TEXT NOT NULL, codigo_cliente TEXT NOT NULL, almacen TEXT NOT NULL, linea_id TEXT NOT NULL,
    linea_nombre TEXT NOT NULL, vendedor TEXT NOT NULL, ventas TEXT NOT NULL, margen TEXT NOT NULL,
    ventas_sin_costo TEXT NOT NULL, renglones INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS dist_vendedores (codigo TEXT NOT NULL PRIMARY KEY, nombre TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dist_totales_mes (mes TEXT NOT NULL, almacen TEXT NOT NULL, ventas TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dist_cargas (
    id INTEGER PRIMARY KEY AUTOINCREMENT, inicio TEXT NOT NULL, fin TEXT, estado TEXT NOT NULL,
    desde TEXT, hasta TEXT, filas INTEGER, usuario TEXT, mensaje TEXT);
"""


def usa_sql_server():
    return bool(os.getenv("CATALOGO_DB_HOST", "").strip())


def conexion():
    if usa_sql_server():
        import pyodbc
        driver = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
        return pyodbc.connect(
            f"DRIVER={{{driver}}};"
            f"SERVER={os.getenv('CATALOGO_DB_HOST')},{os.getenv('CATALOGO_DB_PORT', '1433')};"
            f"DATABASE={os.getenv('CATALOGO_DB_NAME', 'catalogo_luzam')};"
            f"UID={os.getenv('CATALOGO_DB_USER', '')};PWD={os.getenv('CATALOGO_DB_PASSWORD', '')};"
            "Encrypt=yes;TrustServerCertificate=yes;Connection Timeout=15;")
    config.preparar_directorios()
    conn = sqlite3.connect(str(config.DATA_DIR / "luzam_local.sqlite3"), timeout=15)
    conn.executescript(ESQUEMA_SQLITE)
    return conn


def consultar(conn, sql, *parametros):
    """Devuelve una lista de tuplas (acceso por posición en ambos motores)."""
    cur = conn.cursor()
    cur.execute(sql, parametros) if parametros else cur.execute(sql)
    return [tuple(fila) for fila in cur.fetchall()]


def ejecutar(conn, sql, *parametros):
    cur = conn.cursor()
    cur.execute(sql, parametros) if parametros else cur.execute(sql)
    return cur.rowcount


def decimal(valor):
    return Decimal(str(valor)) if valor is not None else Decimal("0")
