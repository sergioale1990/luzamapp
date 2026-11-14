"""Conexión al ERP (SQL Server). La base se elige con DB_NAME: orixdbs
(trabajo) u orixdbs2 (pruebas). Ningún módulo fija el nombre en el código.

Hay dos usuarios SQL (ver db/erp/crear_usuarios_erp.sql):
  - DB_USER: solo lectura. Lo usan todos los reportes y las vistas previas.
  - DB_WRITE_USER: UPDATE acotado. Solo lo usa actualizaciones.aplicar().
"""
import os


def database_name():
    return os.getenv("DB_NAME", "orixdbs")


def _connect(user, password, database=None):
    import pyodbc
    server = os.getenv("DB_SERVER", "")
    if not server:
        raise RuntimeError("Falta configurar DB_SERVER (servidor del ERP).")
    port = os.getenv("DB_PORT", "1433")
    database = database or database_name()
    driver = os.getenv("DB_DRIVER", "ODBC Driver 17 for SQL Server")
    encrypt = os.getenv("DB_ENCRYPT", "no")
    trust_cert = os.getenv("DB_TRUST_SERVER_CERTIFICATE", "yes")
    timeout = os.getenv("DB_TIMEOUT", "30")

    connection_string = (
        f"DRIVER={{{driver}}};"
        f"SERVER={server},{port};"
        f"DATABASE={database};"
        f"UID={user};"
        f"PWD={password};"
        f"Encrypt={encrypt};"
        f"TrustServerCertificate={trust_cert};"
        f"Connection Timeout={timeout};"
    )
    return pyodbc.connect(connection_string)


def get_connection(database=None):
    """Conexión de solo lectura (reportes y vistas previas)."""
    return _connect(os.getenv("DB_USER", ""), os.getenv("DB_PASSWORD", ""), database)


def get_write_connection(database=None):
    """Conexión para aplicar actualizaciones masivas. Sin usuario de
    escritura configurado no se aplica nada: nunca se recurre al de lectura."""
    user = os.getenv("DB_WRITE_USER", "").strip()
    if not user:
        raise ValueError("No hay un usuario de escritura configurado para el ERP "
                         "(ANALITICA_DB_WRITE_USER en el archivo .env).")
    return _connect(user, os.getenv("DB_WRITE_PASSWORD", ""), database)
