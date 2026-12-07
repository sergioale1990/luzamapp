"""Resumen mensual de ventas a distribuidores: del ERP a la base del proyecto.

El tablero nunca consulta el ERP: lee este resumen. Se reconstruye completo
cada noche (y a pedido del administrador), de modo que siempre refleja la
cartera vigente y cualquier venta anulada después. SQL Server: solo SELECT.

Criterios (los mismos de Comparativos y del reporte de Distribuidores):
  - Empresa 98101, ventas válidas (91001), puntos de venta 09003/09004/09007,
    almacenes 05405/05406/05494. No incluye taller.
  - Venta = vtdetvta.vtdpvnmn (total del renglón con descuento, con IVA).
  - Margen = venta − IVA − (costo kardex / cantidad kardex × cantidad vendida),
    con el kardex del mismo documento, producto y almacén (transacción 05605).
  - STIHL agrupa las líneas 45 y 441.
  - Netas de devoluciones: las notas de crédito (vtdevpro/vtdetdev, tipo 10101)
    restan de la venta y del margen del distribuidor, en el mes de la nota. El
    cliente, el asesor y el almacén salen de la venta de origen; el costo
    devuelto sale de la propia nota, no del kardex.

Diferencia con Comparativos: allí un renglón sin costo en el kardex detiene el
reporte. Aquí no puede detenerse el tablero por un renglón, así que esa venta
se cuenta en ventas pero NO en margen, y su importe se acumula aparte
(ventas_sin_costo) para que el tablero muestre qué parte del margen falta.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import logging
import os
from threading import Lock, Thread
import time

import almacen
import cartera

log = logging.getLogger('analitica.distribuidores')
COMPANY = '98101'
ZERO = Decimal('0')
ALMACENES = tuple(cartera.ALMACEN_A_SUCURSAL)   # ('05494', '05405', '05406')

DETALLE_SQL = """
SELECT v.vtvpccli AS customer_id, v.vtvpcven AS seller,
       v.vtvptdoc AS document_type, v.vtvpndoc AS document_id,
       v.vtvpcalm AS warehouse, v.vtvpfdoc AS sale_date,
       d.vtdpnpro AS product_id, d.vtdpcant AS quantity,
       d.vtdpvnmn AS net_sale, d.vtdpivmn AS vat,
       p.ivprline AS line_id, l.ivlidesc AS line_name,
       k.matches, k.kardex_quantity, k.kardex_cost
FROM vtvtapro v
JOIN vtdetvta d ON d.vtdpofic=v.vtvpofic
 AND d.vtdptdoc=v.vtvptdoc AND d.vtdpndoc=v.vtvpndoc
LEFT JOIN ivproduc p ON p.ivprofic=d.vtdpofic AND p.ivprnpro=d.vtdpnpro
LEFT JOIN ivlinpro l ON l.ivliofic=p.ivprofic AND l.ivlicodi=p.ivprline
OUTER APPLY (
 SELECT COUNT(*) AS matches, SUM(k.ivkpcant) AS kardex_quantity,
        SUM(k.ivkpctmn) AS kardex_cost
 FROM ivkardex k
 WHERE k.ivkpofic=v.vtvpofic AND k.ivkptdoc=v.vtvptdoc
   AND k.ivkpndoc=v.vtvpndoc AND k.ivkpnpro=d.vtdpnpro
   AND k.ivkpalma=v.vtvpcalm AND k.ivkpctra='05605'
) k
WHERE v.vtvpofic=? AND v.vtvpesta='91001'
  AND v.vtvptdoc IN ('09003','09004','09007')
  AND v.vtvpcalm IN ({almacenes}) AND v.vtvpccli IN ({clientes})
  AND v.vtvpfdoc>=? AND v.vtvpfdoc<?
"""

# Devoluciones de los distribuidores. El cliente y el asesor son los de la venta
# de origen (la nota de credito no los guarda), y se exige que esa venta siga
# vigente y sea de los mismos puntos de venta y almacenes que cuenta el tablero,
# para restar exactamente de lo que se sumo. El filtro de fecha es el de la nota.
DEVOLUCIONES_SQL = """
SELECT v.vtvpccli AS customer_id, v.vtvpcven AS seller,
       n.vtdvtdoc AS document_type, n.vtdvndoc AS document_id,
       v.vtvpcalm AS warehouse, n.vtdvfdoc AS return_date,
       x.vtpdnpro AS product_id, x.vtpdcant AS quantity,
       x.vtpdvdmn AS net_sale, x.vtpdivmn AS vat, x.vtpdctmn AS cost,
       p.ivprline AS line_id, l.ivlidesc AS line_name
FROM vtdevpro n
JOIN vtdetdev x ON x.vtpdofic=n.vtdvofic
 AND x.vtpdtdoc=n.vtdvtdoc AND x.vtpdndoc=n.vtdvndoc
JOIN vtvtapro v ON v.vtvpofic=n.vtdvofic
 AND v.vtvptdoc=n.vtdvtdve AND v.vtvpndoc=n.vtdvndve
LEFT JOIN ivproduc p ON p.ivprofic=x.vtpdofic AND p.ivprnpro=x.vtpdnpro
LEFT JOIN ivlinpro l ON l.ivliofic=p.ivprofic AND l.ivlicodi=p.ivprline
WHERE n.vtdvofic=? AND n.vtdvesta='91001' AND n.vtdvtdoc='10101'
  AND v.vtvpesta='91001' AND v.vtvptdoc IN ('09003','09004','09007')
  AND v.vtvpcalm IN ({almacenes}) AND v.vtvpccli IN ({clientes})
  AND n.vtdvfdoc>=? AND n.vtdvfdoc<?
"""

# Nombres de los vendedores. El codigo de vendedor de la venta (vtvpcven) es un
# codigo de persona; epersona es el registro de personas del ERP. Se traen todas
# las de la empresa y se filtran en Python: asi no importa si epcodigo es
# numerico o texto en la base (comparar tipos distintos en SQL Server 2008 R2
# puede fallar o no usar el indice).
PERSONAS_SQL = """
SELECT epcodigo AS person_id, epnombre AS person_name
FROM epersona WHERE epoficin=?
"""

# Ventas de TODOS los clientes, para calcular la participación de los distribuidores.
TOTALES_SQL = """
SELECT YEAR(v.vtvpfdoc) AS anio, MONTH(v.vtvpfdoc) AS mes, v.vtvpcalm AS warehouse,
       SUM(d.vtdpvnmn) AS sales
FROM vtvtapro v
JOIN vtdetvta d ON d.vtdpofic=v.vtvpofic
 AND d.vtdptdoc=v.vtvptdoc AND d.vtdpndoc=v.vtvpndoc
WHERE v.vtvpofic=? AND v.vtvpesta='91001'
  AND v.vtvptdoc IN ('09003','09004','09007')
  AND v.vtvpcalm IN ({almacenes}) AND v.vtvpfdoc>=? AND v.vtvpfdoc<?
GROUP BY YEAR(v.vtvpfdoc), MONTH(v.vtvpfdoc), v.vtvpcalm
"""

# Devoluciones de TODOS los clientes, para que el denominador de la
# participacion sea neto igual que el numerador.
TOTALES_DEV_SQL = """
SELECT YEAR(n.vtdvfdoc) AS anio, MONTH(n.vtdvfdoc) AS mes, v.vtvpcalm AS warehouse,
       SUM(x.vtpdvdmn) AS sales
FROM vtdevpro n
JOIN vtdetdev x ON x.vtpdofic=n.vtdvofic
 AND x.vtpdtdoc=n.vtdvtdoc AND x.vtpdndoc=n.vtdvndoc
JOIN vtvtapro v ON v.vtvpofic=n.vtdvofic
 AND v.vtvptdoc=n.vtdvtdve AND v.vtvpndoc=n.vtdvndve
WHERE n.vtdvofic=? AND n.vtdvesta='91001' AND n.vtdvtdoc='10101'
  AND v.vtvpesta='91001' AND v.vtvptdoc IN ('09003','09004','09007')
  AND v.vtvpcalm IN ({almacenes}) AND n.vtdvfdoc>=? AND n.vtdvfdoc<?
GROUP BY YEAR(n.vtdvfdoc), MONTH(n.vtdvfdoc), v.vtvpcalm
"""


def _numero(valor):
    if valor is None:
        return None
    try:
        n = Decimal(str(valor).strip().replace(',', '.'))
    except InvalidOperation:
        return None
    return n if n.is_finite() else None


def _mes(valor):
    if isinstance(valor, (datetime, date)):
        return f'{valor.year:04d}-{valor.month:02d}'
    return str(valor)[:7]


def _codigo(valor, relleno=0):
    texto = str(valor).strip() if valor is not None else ''
    return texto.zfill(relleno) if relleno and texto else texto


def _grupo(acumulado, r, fecha):
    """Grupo (mes, cliente, almacén, línea, vendedor) al que pertenece el renglón."""
    original = _codigo(r['line_id']) or 'SIN_LINEA'
    linea = '45' if original in ('45', '441') else original
    nombre = 'STIHL' if linea == '45' else (str(r.get('line_name') or '').strip() or f'Sin catálogo ({linea})')
    clave = (_mes(fecha), _codigo(r['customer_id']), _codigo(r['warehouse'], 5), linea,
             _codigo(r.get('seller')) or 'SIN_VENDEDOR')
    return acumulado.setdefault(clave, dict(linea_nombre=nombre, ventas=ZERO, margen=ZERO,
                                            ventas_sin_costo=ZERO, renglones=0))


def resumir(filas, acumulado=None):
    """Agrupa renglones de venta por (mes, cliente, almacén, línea, vendedor)."""
    acumulado = acumulado if acumulado is not None else {}
    omitidos = 0
    for r in filas:
        venta = _numero(r['net_sale'])
        if venta is None:
            omitidos += 1   # renglón sin importe: no hay nada que sumar
            continue
        grupo = _grupo(acumulado, r, r['sale_date'])
        grupo['ventas'] += venta
        grupo['renglones'] += 1
        cantidad, iva = _numero(r['quantity']), _numero(r['vat'])
        kcant, kcosto = _numero(r['kardex_quantity']), _numero(r['kardex_cost'])
        con_costo = (int(r['matches'] or 0) >= 1 and None not in (cantidad, iva, kcant, kcosto)
                     and cantidad > 0 and kcant != 0 and kcosto / kcant >= 0)
        if con_costo:
            grupo['margen'] += venta - iva - (kcosto / kcant) * cantidad
        else:
            grupo['ventas_sin_costo'] += venta
    return acumulado, omitidos


def resumir_devoluciones(filas, acumulado=None):
    """Resta las notas de crédito del mismo grupo que su venta de origen.

    Resta en el mes de la nota, no en el de la venta que anula: es el criterio
    contable, de modo que una venta de diciembre devuelta en enero resta en
    enero. El costo devuelto viene en la propia nota, así que el margen
    devuelto es exacto. Si faltara el costo se resta la venta y no el margen,
    la misma regla que para una venta sin costo. Un grupo puede quedar en
    negativo si en el mes se devolvió más de lo que se vendió.
    """
    acumulado = acumulado if acumulado is not None else {}
    omitidos = 0
    for r in filas:
        venta = _numero(r['net_sale'])
        if venta is None:
            omitidos += 1   # nota sin importe: no hay nada que restar
            continue
        grupo = _grupo(acumulado, r, r['return_date'])
        grupo['ventas'] -= venta
        grupo['renglones'] += 1
        iva, costo = _numero(r['vat']), _numero(r['cost'])
        if iva is not None and costo is not None and costo >= 0:
            grupo['margen'] -= venta - iva - costo
        else:
            grupo['ventas_sin_costo'] += venta
    return acumulado, omitidos


def _leer(cur, sql, *parametros):
    cur.execute(sql, *parametros)
    columnas = [c[0] for c in cur.description]
    return [dict(zip(columnas, fila)) for fila in cur.fetchall()]


def historia_desde(hoy=None):
    """Primer día del año de hace (DIST_HISTORIA_ANIOS − 1) años. Por defecto: 3 años calendario."""
    hoy = hoy or date.today()
    anios = max(2, int(os.getenv('DIST_HISTORIA_ANIOS', '3')))   # mínimo 2 para comparar contra el año anterior
    return date(hoy.year - anios + 1, 1, 1)


def nombres_de_vendedores(cur, codigos):
    """Nombre de cada codigo de vendedor, buscado en el registro de personas.

    Es informacion de presentacion: si la consulta falla (por ejemplo, si el
    usuario del ERP no tiene permiso sobre epersona) se devuelve vacio y el
    tablero muestra el codigo. Nunca debe impedir la actualizacion de datos."""
    if not codigos:
        return {}, None
    try:
        personas = {}
        for r in _leer(cur, PERSONAS_SQL, COMPANY):
            nombre = str(r['person_name'] or '').strip()
            if nombre:
                personas[_codigo(r['person_id'])] = nombre[:200]
        return {c: personas[c] for c in codigos if c in personas}, None
    except Exception as exc:
        log.warning('No se pudieron leer los nombres de los vendedores: %s', exc)
        return {}, str(exc)


def extraer(clientes, desde, hasta_exclusivo, erp_factory=None):
    """Lee el ERP año por año (para no traer todo de una vez)."""
    if erp_factory is None:
        from db import get_connection
        erp_factory = get_connection
    marcas = ','.join('?' for _ in ALMACENES)
    conn = erp_factory()
    try:
        cur = conn.cursor()
        acumulado, omitidos = {}, 0
        if clientes:
            huecos = ','.join('?' for _ in clientes)
            sql = DETALLE_SQL.format(almacenes=marcas, clientes=huecos)
            sql_dev = DEVOLUCIONES_SQL.format(almacenes=marcas, clientes=huecos)
            inicio = desde
            while inicio < hasta_exclusivo:
                fin = min(date(inicio.year + 1, 1, 1), hasta_exclusivo)
                _, n = resumir(_leer(cur, sql, COMPANY, *ALMACENES, *clientes, inicio, fin), acumulado)
                omitidos += n
                _, n = resumir_devoluciones(
                    _leer(cur, sql_dev, COMPANY, *ALMACENES, *clientes, inicio, fin), acumulado)
                omitidos += n
                inicio = fin
        totales = {}
        for r in _leer(cur, TOTALES_SQL.format(almacenes=marcas), COMPANY, *ALMACENES, desde, hasta_exclusivo):
            clave = (f"{int(r['anio']):04d}-{int(r['mes']):02d}", _codigo(r['warehouse'], 5))
            totales[clave] = totales.get(clave, ZERO) + (_numero(r['sales']) or ZERO)
        # El denominador de la participación también va neto de devoluciones.
        for r in _leer(cur, TOTALES_DEV_SQL.format(almacenes=marcas), COMPANY, *ALMACENES, desde, hasta_exclusivo):
            clave = (f"{int(r['anio']):04d}-{int(r['mes']):02d}", _codigo(r['warehouse'], 5))
            totales[clave] = totales.get(clave, ZERO) - (_numero(r['sales']) or ZERO)
        vendedores, aviso = nombres_de_vendedores(cur, sorted({k[4] for k in acumulado}))
        return acumulado, totales, omitidos, vendedores, aviso
    finally:
        conn.close()   # sin commit: solo lectura


def ahora_bolivia():
    """Bolivia no cambia de hora: UTC−4 fijo. No depende de la zona del contenedor."""
    return datetime.utcnow() - timedelta(hours=4)


_candado = Lock()


def en_curso():
    return _candado.locked()


def reconstruir(usuario='automático', erp_factory=None, hoy=None):
    """Reemplaza el resumen completo. Si algo falla, se conserva el anterior."""
    if not _candado.acquire(blocking=False):
        raise ValueError('Ya hay una actualización de datos en curso.')
    hoy = hoy or date.today()
    desde, hasta = historia_desde(hoy), hoy + timedelta(days=1)
    inicio = ahora_bolivia().isoformat(timespec='seconds')
    conn = almacen.conexion()
    try:
        cartera.sembrar_si_vacia(conn)
        almacen.ejecutar(conn, 'INSERT INTO dist_cargas (inicio, estado, desde, hasta, usuario) VALUES (?, ?, ?, ?, ?)',
                         inicio, 'EN_CURSO', _mes(desde), _mes(hoy), usuario)
        carga_id = almacen.consultar(conn, 'SELECT MAX(id) FROM dist_cargas')[0][0]   # el candado garantiza que es la nuestra
        conn.commit()
        try:
            clientes = [d['codigo'] for d in cartera.listar_distribuidores(conn)]
            acumulado, totales, omitidos, vendedores, aviso = extraer(clientes, desde, hasta, erp_factory)
            almacen.ejecutar(conn, 'DELETE FROM dist_ventas_mes')
            almacen.ejecutar(conn, 'DELETE FROM dist_totales_mes')
            almacen.ejecutar(conn, 'DELETE FROM dist_vendedores')
            cur = conn.cursor()
            if acumulado:
                cur.executemany('INSERT INTO dist_ventas_mes (mes, codigo_cliente, almacen, linea_id, linea_nombre, '
                                'vendedor, ventas, margen, ventas_sin_costo, renglones) VALUES (?,?,?,?,?,?,?,?,?,?)',
                                [(k[0], k[1], k[2], k[3], g['linea_nombre'][:150], k[4], round(g['ventas'], 2),
                                  round(g['margen'], 2), round(g['ventas_sin_costo'], 2), g['renglones'])
                                 for k, g in acumulado.items()])
            if vendedores:
                cur.executemany('INSERT INTO dist_vendedores (codigo, nombre) VALUES (?,?)',
                                sorted(vendedores.items()))
            if totales:
                cur.executemany('INSERT INTO dist_totales_mes (mes, almacen, ventas) VALUES (?,?,?)',
                                [(k[0], k[1], round(v, 2)) for k, v in totales.items()])
            mensaje = f'{len(clientes)} distribuidores, {len(acumulado)} filas de resumen.'
            if omitidos:
                mensaje += f' {omitidos} renglones sin importe fueron omitidos.'
            if aviso:
                mensaje += f' No se pudieron leer los nombres de los vendedores ({aviso[:150]}).'
            almacen.ejecutar(conn, 'UPDATE dist_cargas SET fin = ?, estado = ?, filas = ?, mensaje = ? WHERE id = ?',
                             ahora_bolivia().isoformat(timespec='seconds'), 'OK', len(acumulado), mensaje, carga_id)
            conn.commit()   # resumen nuevo y registro de carga, todo o nada
            return dict(estado='OK', filas=len(acumulado), mensaje=mensaje)
        except Exception as exc:
            conn.rollback()
            almacen.ejecutar(conn, 'UPDATE dist_cargas SET fin = ?, estado = ?, mensaje = ? WHERE id = ?',
                             ahora_bolivia().isoformat(timespec='seconds'), 'ERROR', str(exc)[:500], carga_id)
            conn.commit()
            raise
    finally:
        conn.close()
        _candado.release()


def reconstruir_en_segundo_plano(usuario):
    if en_curso():
        raise ValueError('Ya hay una actualización de datos en curso.')

    def correr():
        try:
            reconstruir(usuario)
        except Exception:
            log.exception('Falló la actualización del resumen de distribuidores')
    Thread(target=correr, daemon=True).start()


def ultima_carga(conn):
    filas = almacen.consultar(conn, 'SELECT inicio, fin, estado, desde, hasta, filas, usuario, mensaje '
                                    'FROM dist_cargas ORDER BY id')
    if not filas:
        return dict(ultima=None, ultima_correcta=None, en_curso=en_curso())
    claves = ('inicio', 'fin', 'estado', 'desde', 'hasta', 'filas', 'usuario', 'mensaje')
    cargas = [dict(zip(claves, f)) for f in filas]
    correctas = [c for c in cargas if c['estado'] == 'OK']
    return dict(ultima=cargas[-1], ultima_correcta=correctas[-1] if correctas else None, en_curso=en_curso())


def programar_nocturna():
    """Hilo que reconstruye el resumen una vez al día (hora de Bolivia, UTC−4).
    DIST_ACTUALIZACION_HORA='02:30' por defecto; vacío lo desactiva. También
    reconstruye al arrancar si todavía no hay ninguna carga correcta."""
    hora = os.getenv('DIST_ACTUALIZACION_HORA', '02:30').strip()
    if not hora:
        return
    hh, mm = (int(x) for x in hora.split(':'))

    def bucle():
        time.sleep(20)   # dar tiempo a que la base del proyecto termine de arrancar
        while True:
            try:
                ahora = ahora_bolivia()
                conn = almacen.conexion()
                try:
                    correcta = ultima_carga(conn)['ultima_correcta']
                finally:
                    conn.close()
                # Una carga por día: si el servicio se reinicia a media mañana
                # no vuelve a consultar el ERP, salvo que la de anoche no exista.
                hecha_hoy = correcta is not None and correcta['inicio'][:10] == ahora.date().isoformat()
                if correcta is None or ((ahora.hour, ahora.minute) >= (hh, mm) and not hecha_hoy):
                    reconstruir('automático')
            except Exception:
                log.exception('Actualización programada del resumen de distribuidores')
                time.sleep(1800)   # reintentar en media hora
            time.sleep(60)
    Thread(target=bucle, daemon=True).start()


def leer_resumen(conn):
    return [dict(mes=str(f[0]).strip(), codigo_cliente=str(f[1]).strip(), almacen=str(f[2]).strip(),
                 linea_id=str(f[3]).strip(), linea_nombre=str(f[4]).strip(), vendedor=str(f[5]).strip(),
                 ventas=almacen.decimal(f[6]), margen=almacen.decimal(f[7]),
                 ventas_sin_costo=almacen.decimal(f[8]), renglones=int(f[9]))
            for f in almacen.consultar(conn, 'SELECT mes, codigo_cliente, almacen, linea_id, linea_nombre, vendedor, '
                                             'ventas, margen, ventas_sin_costo, renglones FROM dist_ventas_mes')]


def leer_totales(conn):
    return {(str(f[0]).strip(), str(f[1]).strip()): almacen.decimal(f[2])
            for f in almacen.consultar(conn, 'SELECT mes, almacen, ventas FROM dist_totales_mes')}


def leer_vendedores(conn):
    """{codigo de vendedor: nombre}, copiado del registro de personas del ERP."""
    return {str(f[0]).strip(): str(f[1]).strip()
            for f in almacen.consultar(conn, 'SELECT codigo, nombre FROM dist_vendedores')}
