"""Configuración del servicio tomada del entorno (ver .env.example en la raíz)."""
import os
from pathlib import Path

DATA_DIR = Path(os.getenv("ANALITICA_DATA_DIR", Path(__file__).resolve().parent / "_datos"))
EXPORT_DIR = DATA_DIR / "exportaciones"
JWT_SECRET = os.getenv("JWT_SECRET", "")


def _roles(variable, por_defecto):
    return {r.strip().upper() for r in os.getenv(variable, por_defecto).split(",") if r.strip()}


# Qué rol entra a cada módulo (los mismos roles que emite catalogo-service):
#   ADMIN    - todo.
#   VENTAS   - comparativos de gestiones.
#   GERENCIA - reportes de distribuidores.
# Las listas de precios no pasan por este servicio (ver catalogo-service).
PERMISOS = {
    "comparativos": _roles("ANALITICA_ROLES_COMPARATIVOS", "ADMIN,VENTAS"),
    "distribuidores": _roles("ANALITICA_ROLES_DISTRIBUIDORES", "ADMIN,GERENCIA"),
    # Reportes de ventas, inventario por producto, Dataset IA y prueba de conexión.
    "gestion": _roles("ANALITICA_ROLES_GESTION", "ADMIN"),
    # Reporte del taller (ingresos, margen, tecnicos y lineas).
    "taller": _roles("ANALITICA_ROLES_TALLER", "ADMIN,VENTAS"),
    # Tablero de inventario, rotacion y abastecimiento (Gerencia de Logistica).
    "inventario": _roles("ANALITICA_ROLES_INVENTARIO", "ADMIN,GERENCIA"),
    # Mantener la cartera de distribuidores (asesor, ciudad) y forzar la
    # actualización de datos del tablero. Ver el tablero es "distribuidores".
    "cartera": _roles("ANALITICA_ROLES_CARTERA", "ADMIN"),
    # Actualizaciones masivas sobre el ERP y su bitácora.
    "actualizaciones": _roles("ANALITICA_ROLES_ACTUALIZACIONES", "ADMIN"),
}


def permisos_de(rol):
    return sorted(modulo for modulo, roles in PERMISOS.items() if rol in roles)


# Interruptor general de las actualizaciones masivas sobre el ERP.
PERMITIR_ESCRITURA_ERP = os.getenv("PERMITIR_ESCRITURA_ERP", "no").strip().lower() in ("si", "sí", "yes", "true", "1")


def preparar_directorios():
    for carpeta in (DATA_DIR, EXPORT_DIR):
        carpeta.mkdir(parents=True, exist_ok=True)
