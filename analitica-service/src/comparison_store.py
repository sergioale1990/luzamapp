"""Clasificaciones locales. Esta conexión SQLite nunca apunta al SQL Server."""
from contextlib import closing
from pathlib import Path
import sqlite3

from config import DATA_DIR

DATABASE_PATH = DATA_DIR / 'comparativos_local.sqlite3'
ORIGINS = ('Nacional', 'Importada')


def canonical_line(line_id):
    key = str(line_id).strip()
    return '45' if key in ('45', '441') else key


def open_store(path=None):
    conn = sqlite3.connect(str(path or DATABASE_PATH), timeout=10)
    try:
        conn.execute('''CREATE TABLE IF NOT EXISTS line_origins (
            company TEXT NOT NULL, line_id TEXT NOT NULL,
            origin TEXT NOT NULL CHECK(origin IN ('Nacional','Importada')),
            PRIMARY KEY(company,line_id))''')
        conn.commit()
        return conn
    except Exception:
        conn.close()
        raise


def load_origins(path=None):
    with closing(open_store(path)) as conn:
        return dict(conn.execute('SELECT line_id,origin FROM line_origins WHERE company=?', ('98101',)))


def save_origins(origins, path=None, only_missing=False):
    # Validar antes de comenzar, para no guardar cambios parciales.
    normalized = {}
    for line_id, origin in origins.items():
        if origin == 'Sin clasificar':
            continue
        if origin not in ORIGINS:
            raise ValueError(f'Origen inválido para la línea {line_id}.')
        key = canonical_line(line_id)
        if not key:
            raise ValueError('Código de línea vacío.')
        if key in normalized and normalized[key] != origin:
            raise ValueError('Las líneas agrupadas de STIHL deben tener el mismo origen.')
        normalized[key] = origin
    with closing(open_store(path)) as conn, conn:
        for key, origin in normalized.items():
            if only_missing:
                conn.execute('INSERT OR IGNORE INTO line_origins(company,line_id,origin) VALUES(?,?,?)',
                             ('98101', key, origin))
            else:
                conn.execute('INSERT OR REPLACE INTO line_origins(company,line_id,origin) VALUES(?,?,?)',
                             ('98101', key, origin))


def set_origin(line_id, origin, path=None):
    if origin == 'Sin clasificar':
        with closing(open_store(path)) as conn, conn:
            conn.execute('DELETE FROM line_origins WHERE company=? AND line_id=?',
                         ('98101', canonical_line(line_id)))
    else:
        save_origins({line_id: origin}, path)
