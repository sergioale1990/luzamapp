"""Cartera de distribuidores: qué asesor, ciudad y sucursal atiende a cada uno.

Es la clasificación propia del sistema (no se escribe en el ERP). Reglas:
  - Cada distribuidor tiene un único asesor responsable.
  - La sucursal del distribuidor es SIEMPRE la de su asesor: no se guarda aparte,
    así no pueden contradecirse. La ciudad sí es propia del distribuidor (hay
    distribuidores de Cochabamba o Santa Cruz atendidos desde Tarija).
  - Los distribuidores no se borran: se desactivan, para conservar su historial.
"""
from datetime import datetime
import json
from pathlib import Path

import almacen

# Sucursal -> almacén y punto de venta en el ERP.
SUCURSALES = {
    'TARIJA': dict(nombre='Tarija', almacen='05494', punto_venta='09007'),
    'SUCRE': dict(nombre='Sucre', almacen='05405', punto_venta='09003'),
    'LA PAZ': dict(nombre='La Paz', almacen='05406', punto_venta='09004'),
}
ALMACEN_A_SUCURSAL = {v['almacen']: k for k, v in SUCURSALES.items()}
SEMILLA = Path(__file__).with_name('semilla_cartera.json')


def _texto(valor, nombre, maximo, obligatorio=True):
    limpio = ' '.join(str(valor or '').split())
    if obligatorio and not limpio:
        raise ValueError(f'Falta {nombre}.')
    if len(limpio) > maximo:
        raise ValueError(f'{nombre.capitalize()} admite hasta {maximo} caracteres.')
    return limpio or None


def _sucursal(valor):
    clave = ' '.join(str(valor or '').upper().split())
    if clave not in SUCURSALES:
        raise ValueError('Sucursal inválida. Usa TARIJA, SUCRE o LA PAZ.')
    return clave


def _ahora():
    return datetime.now().isoformat(timespec='seconds')


def listar_asesores(conn):
    return [dict(id=f[0], nombre=f[1], sucursal=f[2], codigo_vendedor=f[3], activo=bool(f[4]))
            for f in almacen.consultar(conn, 'SELECT id, nombre, sucursal, codigo_vendedor, activo '
                                             'FROM dist_asesores ORDER BY sucursal, nombre')]


def listar_distribuidores(conn, solo_activos=False):
    """Cada distribuidor con su asesor y la sucursal que le corresponde."""
    filas = almacen.consultar(conn, '''
        SELECT d.codigo_cliente, d.nombre, d.ciudad, d.asesor_id, a.nombre, a.sucursal,
               d.observacion, d.activo, d.actualizado_en, d.actualizado_por
        FROM dist_distribuidores d JOIN dist_asesores a ON a.id = d.asesor_id
        ORDER BY d.nombre, d.codigo_cliente''')
    lista = [dict(codigo=str(f[0]).strip(), nombre=f[1], ciudad=f[2], asesor_id=f[3], asesor=f[4], sucursal=f[5],
                  observacion=f[6], activo=bool(f[7]), actualizado_en=f[8], actualizado_por=f[9]) for f in filas]
    return [d for d in lista if d['activo']] if solo_activos else lista


def _asesor(conn, asesor_id):
    filas = almacen.consultar(conn, 'SELECT id, nombre, sucursal FROM dist_asesores WHERE id = ?', asesor_id)
    if not filas:
        raise ValueError('El asesor indicado no existe.')
    return filas[0]


def guardar_asesor(conn, datos, asesor_id=None):
    nombre = _texto(datos.get('nombre'), 'el nombre del asesor', 100)
    sucursal = _sucursal(datos.get('sucursal'))
    codigo = _texto(datos.get('codigo_vendedor'), 'el código de vendedor', 30, obligatorio=False)
    activo = 1 if datos.get('activo', True) else 0
    repetido = almacen.consultar(conn, 'SELECT id FROM dist_asesores WHERE UPPER(nombre) = ?', nombre.upper())
    if repetido and repetido[0][0] != asesor_id:
        raise ValueError(f'Ya existe un asesor llamado {nombre}.')
    if asesor_id is None:
        almacen.ejecutar(conn, 'INSERT INTO dist_asesores (nombre, sucursal, codigo_vendedor, activo) VALUES (?, ?, ?, ?)',
                         nombre, sucursal, codigo, activo)
    else:
        _asesor(conn, asesor_id)
        if not activo and almacen.consultar(
                conn, 'SELECT COUNT(*) FROM dist_distribuidores WHERE asesor_id = ? AND activo = 1', asesor_id)[0][0]:
            raise ValueError('Ese asesor tiene distribuidores activos. Reasígnalos antes de desactivarlo.')
        almacen.ejecutar(conn, 'UPDATE dist_asesores SET nombre = ?, sucursal = ?, codigo_vendedor = ?, activo = ? WHERE id = ?',
                         nombre, sucursal, codigo, activo, asesor_id)
    conn.commit()


def guardar_distribuidor(conn, datos, usuario, codigo=None):
    """codigo=None crea; con código modifica el existente."""
    nuevo = codigo is None
    codigo = _texto(datos.get('codigo') if nuevo else codigo, 'el código de cliente', 30)
    if not codigo.isdigit():
        raise ValueError('El código de cliente debe ser el código numérico del ERP.')
    existe = almacen.consultar(conn, 'SELECT codigo_cliente FROM dist_distribuidores WHERE codigo_cliente = ?', codigo)
    if nuevo and existe:
        raise ValueError(f'El cliente {codigo} ya está en la cartera.')
    if not nuevo and not existe:
        raise ValueError(f'El cliente {codigo} no está en la cartera.')
    nombre = _texto(datos.get('nombre'), 'el nombre', 200)
    ciudad = _texto(datos.get('ciudad'), 'la ciudad', 60)
    asesor = _asesor(conn, datos.get('asesor_id'))
    observacion = _texto(datos.get('observacion'), 'la observación', 300, obligatorio=False)
    activo = 1 if datos.get('activo', True) else 0
    if nuevo:
        almacen.ejecutar(conn, '''INSERT INTO dist_distribuidores
            (codigo_cliente, nombre, ciudad, asesor_id, observacion, activo, actualizado_en, actualizado_por)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', codigo, nombre, ciudad, asesor[0], observacion, activo, _ahora(), usuario)
    else:
        almacen.ejecutar(conn, '''UPDATE dist_distribuidores SET nombre = ?, ciudad = ?, asesor_id = ?, observacion = ?,
            activo = ?, actualizado_en = ?, actualizado_por = ? WHERE codigo_cliente = ?''',
                         nombre, ciudad, asesor[0], observacion, activo, _ahora(), usuario, codigo)
    conn.commit()
    return codigo


def sembrar_si_vacia(conn):
    """Carga inicial desde semilla_cartera.json. Solo actúa con la cartera vacía,
    así nunca pisa cambios hechos después desde la pantalla."""
    if almacen.consultar(conn, 'SELECT COUNT(*) FROM dist_asesores')[0][0]:
        return 0
    semilla = json.loads(SEMILLA.read_text(encoding='utf-8'))
    for a in semilla['asesores']:
        almacen.ejecutar(conn, 'INSERT INTO dist_asesores (nombre, sucursal, activo) VALUES (?, ?, 1)',
                         a['nombre'], _sucursal(a['sucursal']))
    ids = {f[1]: f[0] for f in almacen.consultar(conn, 'SELECT id, nombre FROM dist_asesores')}
    for d in semilla['distribuidores']:
        almacen.ejecutar(conn, '''INSERT INTO dist_distribuidores
            (codigo_cliente, nombre, ciudad, asesor_id, observacion, activo, actualizado_en, actualizado_por)
            VALUES (?, ?, ?, ?, ?, 1, ?, ?)''', d['codigo'], d['nombre'], d['ciudad'], ids[d['asesor']],
                         d.get('observacion'), _ahora(), 'carga inicial')
    conn.commit()
    return len(semilla['distribuidores'])


def conciliar(conn, padron_erp):
    """Compara la cartera con los clientes que el ERP tiene con lista 2.
    padron_erp: {codigo: {'name':..., 'status':...}} (distributor_report.get_directory)."""
    propios = {d['codigo']: d for d in listar_distribuidores(conn)}
    activos = {c for c, d in propios.items() if d['activo']}
    sin_clasificar = [dict(codigo=c, nombre=p['name'], estado=p['status'])
                      for c, p in padron_erp.items() if c not in propios]
    sin_lista2 = [dict(codigo=c, nombre=propios[c]['nombre'], asesor=propios[c]['asesor'])
                  for c in sorted(activos) if c not in padron_erp]
    desactivados_con_lista2 = [dict(codigo=c, nombre=d['nombre']) for c, d in propios.items()
                               if not d['activo'] and c in padron_erp]
    return dict(lista2_en_erp=len(padron_erp), en_cartera=len(activos),
                sin_clasificar=sorted(sin_clasificar, key=lambda x: x['nombre']),
                sin_lista2=sin_lista2, desactivados_con_lista2=desactivados_con_lista2)
