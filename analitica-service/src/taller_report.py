"""Reporte del taller: ingresos, margen, producción por técnico y por línea.

Fuente: las facturas de servicio del taller (`vsevtase` / `vsdvtase`, tipos de
documento 186xx, uno por sucursal) en estado vigente. Cada renglón es mano de
obra o un repuesto, según la clase del renglón (`vsclaser.vscsclsp`:
18801 = servicio, 18802 = inventario).

Todo se calcula en bolivianos: el taller factura en Bs y el costo del repuesto
queda guardado en Bs en la propia factura, así que no interviene ningún tipo de
cambio.

    ingreso            = vsdfinmn − vsdfivmn   (neto tras descuento, sin IVA)
    margen de servicio = ingreso               (la mano de obra no tiene costo)
    margen de repuesto = ingreso − vsdfctmn    (costo del renglón de la factura)

No se resta el impuesto a las transacciones, igual que en Comparativos.
Verificado contra el ERP: ningún servicio tiene costo y ningún repuesto
facturado desde 2024 carece de él.

SQL Server: solo SELECT.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

COMPANY = '98101'
ZERO = Decimal('0')
SERVICIO, REPUESTO = '18801', '18802'
VIGENTE = '91001'
CON_ORDEN = '18701'

# Sucursales del taller: tipos de documento 186xx (18600 es el encabezado del grupo).
SUCURSALES_SQL = """
SELECT pacodigo AS codigo, padescri AS nombre
FROM cobparam WHERE paoficin=? AND pacodigo LIKE '186%' AND pacodigo<>'18600'
ORDER BY pacodigo
"""

DETALLE_SQL = """
SELECT c.vseftdoc AS doc_tipo, c.vsefndoc AS doc_numero, c.vsefftra AS fecha,
       c.vsefccli AS cliente_id, c.vsefnomb AS cliente, c.vseforiv AS origen,
       d.vsdfncor AS renglon, d.vsdfnpro AS codigo, d.vsdfccse AS clase_id,
       d.vsdfcant AS cantidad, d.vsdfibmn AS bruto, d.vsdfdcmn AS descuento,
       d.vsdfinmn AS neto, d.vsdfivmn AS iva, d.vsdfitmn AS it, d.vsdfctmn AS costo,
       s.vscsdesc AS clase, s.vscsclsp AS tipo,
       p.ivprdesc AS producto, p.ivprcfab AS codigo_fabrica, p.ivprline AS linea_id,
       l.ivlidesc AS linea, sv.vsprdesc AS servicio,
       sr.vsdscope AS tecnico_id, t.vspsnomb AS tecnico, t.vspscrgo AS tecnico_cargo,
       ro.vsvonord AS orden, ot.vsotfrec AS orden_recibida, ot.vsotfrco AS orden_concluida,
       ob.vsobdesc AS objeto
FROM vsevtase c
JOIN vsdvtase d ON d.vsdfofic=c.vsefofic AND d.vsdfndoc=c.vsefndoc AND d.vsdftdoc=c.vseftdoc
JOIN vsclaser s ON s.vscsofic=d.vsdfofic AND s.vscscodi=d.vsdfccse
LEFT JOIN ivproduc p ON p.ivprofic=d.vsdfofic AND p.ivprnpro=d.vsdfnpro AND s.vscsclsp='18802'
LEFT JOIN ivlinpro l ON l.ivliofic=p.ivprofic AND l.ivlicodi=p.ivprline
LEFT JOIN vsproduc sv ON sv.vsprofic=d.vsdfofic AND sv.vsprcodi=d.vsdfnpro AND s.vscsclsp='18801'
LEFT JOIN vsdserea sr ON sr.vsdsofic=d.vsdfofic AND sr.vsdsncor=d.vsdfidco AND s.vscsclsp='18801'
LEFT JOIN vspsvcio t ON t.vspsofic=d.vsdfofic AND t.vspscodi=sr.vsdscope
LEFT JOIN vsrotvse ro ON ro.vsvoofic=c.vsefofic AND ro.vsvonvta=c.vsefndoc AND ro.vsvotdve=c.vseftdoc
LEFT JOIN vsordtra ot ON ot.vsotofic=ro.vsvoofic AND ot.vsotnord=ro.vsvonord AND ot.vsottdoc=ro.vsvotdot
LEFT JOIN vsobjeto ob ON ob.vsobofic=ot.vsotofic AND ob.vsobcobj=ot.vsotcobj
WHERE c.vsefofic=? AND c.vsefesta=? AND c.vseftdoc IN ({documentos})
  AND c.vsefftra>=? AND c.vsefftra<?
ORDER BY c.vsefftra, c.vseftdoc, c.vsefndoc, d.vsdfncor
"""

CARGOS_SQL = "SELECT pacodigo AS codigo, padescri AS nombre FROM cobparam WHERE paoficin=? AND pacodigo LIKE '201%'"


def numero(valor, campo='importe'):
    if valor is None:
        return ZERO
    try:
        resultado = Decimal(str(valor).strip().replace(',', '.'))
    except InvalidOperation:
        raise ValueError(f'Valor no numérico en {campo}: {valor}') from None
    if not resultado.is_finite():
        raise ValueError(f'Valor no finito en {campo}.')
    return resultado


def texto(valor, por_defecto=''):
    return ' '.join(str(valor).split()) if valor is not None else por_defecto


def validar(desde, hasta):
    primero, ultimo = date.fromisoformat(str(desde)), date.fromisoformat(str(hasta))
    if primero > ultimo:
        raise ValueError('La fecha inicial es posterior a la final.')
    if primero.year < 1753 or ultimo == date.max:
        raise ValueError('Rango de fechas inválido.')
    return primero, ultimo


def _conexion(connection_factory):
    if connection_factory is None:
        from db import get_connection
        return get_connection()
    return connection_factory()


def _leer(cur, sql, *parametros):
    cur.execute(sql, *parametros)
    columnas = [c[0] for c in cur.description]
    return [dict(zip(columnas, fila)) for fila in cur.fetchall()]


def sucursales(connection_factory=None):
    conn = _conexion(connection_factory)
    try:
        return {texto(r['codigo']): texto(r['nombre'])
                for r in _leer(conn.cursor(), SUCURSALES_SQL, COMPANY)}
    finally:
        conn.close()


def preparar(filas, cargos=None):
    """Convierte los renglones del ERP en el reporte. Función pura: no consulta nada."""
    cargos = cargos or {}
    detalle, avisos = [], []
    for r in filas:
        tipo = texto(r['tipo'])
        if tipo not in (SERVICIO, REPUESTO):
            raise ValueError(f"Clase de renglón desconocida ({r['clase_id']}) en la factura "
                             f"{r['doc_tipo']}/{r['doc_numero']}.")
        es_servicio = tipo == SERVICIO
        neto, iva = numero(r['neto'], 'neto'), numero(r['iva'], 'IVA')
        costo = ZERO if es_servicio else numero(r['costo'], 'costo')
        ingreso = neto - iva
        descripcion = texto(r['servicio'] if es_servicio else r['producto']) or f"Código {r['codigo']}"
        tecnico = texto(r['tecnico']) or ('Sin técnico registrado' if es_servicio else '')
        if es_servicio and not texto(r['tecnico']):
            avisos.append(f"Servicio sin técnico en la factura {texto(r['doc_tipo'])}/{r['doc_numero']}.")
        if not es_servicio and costo <= ZERO:
            avisos.append(f"Repuesto sin costo en la factura {texto(r['doc_tipo'])}/{r['doc_numero']}: {descripcion}.")
        fecha = r['fecha'] if isinstance(r['fecha'], (date, datetime)) else datetime.fromisoformat(str(r['fecha']))
        detalle.append(dict(
            fecha=fecha.date() if isinstance(fecha, datetime) else fecha,
            mes=f'{fecha.year:04d}-{fecha.month:02d}',
            sucursal=texto(r['doc_tipo']), documento=f"{texto(r['doc_tipo'])}-{r['doc_numero']}",
            cliente_id=texto(r['cliente_id']), cliente=texto(r['cliente']),
            con_orden=texto(r['origen']) == CON_ORDEN, orden=r['orden'], objeto=texto(r['objeto']),
            es_servicio=es_servicio, clase=texto(r['clase']), descripcion=descripcion,
            codigo=texto(r['codigo']), codigo_fabrica=texto(r['codigo_fabrica']),
            linea_id=texto(r['linea_id']), linea=texto(r['linea']),
            tecnico=tecnico, cargo=cargos.get(texto(r['tecnico_cargo']), ''),
            cantidad=numero(r['cantidad'], 'cantidad'), bruto=numero(r['bruto'], 'bruto'),
            descuento=numero(r['descuento'], 'descuento'), neto=neto, iva=iva, it=numero(r['it'], 'IT'),
            ingreso=ingreso, costo=costo, margen=ingreso - costo))
    return detalle, sorted(set(avisos))


def _vacio(**extra):
    return dict(renglones=0, cantidad=ZERO, bruto=ZERO, descuento=ZERO, neto=ZERO, iva=ZERO,
                ingreso=ZERO, costo=ZERO, margen=ZERO, **extra)


def _sumar(destino, fila):
    destino['renglones'] += 1
    for campo in ('cantidad', 'bruto', 'descuento', 'neto', 'iva', 'ingreso', 'costo', 'margen'):
        destino[campo] += fila[campo]


def _cerrar(grupo):
    """Agrega el % de margen sobre el ingreso sin IVA."""
    return dict(grupo, margen_pct=(grupo['margen'] / grupo['ingreso']) if grupo['ingreso'] else None)


def agrupar(detalle, clave, filtro=None, extras=None):
    grupos = {}
    for f in detalle:
        if filtro and not filtro(f):
            continue
        nombre = clave(f)
        grupo = grupos.setdefault(nombre, _vacio(nombre=nombre, **{k: v(f) for k, v in (extras or {}).items()}))
        _sumar(grupo, f)
    return sorted((_cerrar(g) for g in grupos.values()), key=lambda g: (-g['ingreso'], g['nombre']))


def resumir(detalle, avisos=(), nombres_sucursal=None):
    nombres_sucursal = nombres_sucursal or {}
    servicios = [f for f in detalle if f['es_servicio']]
    repuestos = [f for f in detalle if not f['es_servicio']]

    def total(filas):
        acumulado = _vacio()
        for f in filas:
            _sumar(acumulado, f)
        return _cerrar(acumulado)

    documentos = {f['documento'] for f in detalle}
    ordenes = {f['orden'] for f in detalle if f['orden']}
    return dict(
        total=total(detalle), servicios=total(servicios), repuestos=total(repuestos),
        facturas=len(documentos), ordenes=len(ordenes),
        facturas_sin_orden=len({f['documento'] for f in detalle if not f['con_orden']}),
        clientes=len({f['cliente_id'] for f in detalle}),
        por_mes=sorted(agrupar(detalle, lambda f: f['mes']), key=lambda g: g['nombre']),
        por_mes_servicios={g['nombre']: g for g in agrupar(servicios, lambda f: f['mes'])},
        por_mes_repuestos={g['nombre']: g for g in agrupar(repuestos, lambda f: f['mes'])},
        por_clase=agrupar(detalle, lambda f: f['clase'] or 'Sin clase'),
        por_sucursal=agrupar(detalle, lambda f: nombres_sucursal.get(f['sucursal'], f['sucursal'])),
        por_tecnico=agrupar(servicios, lambda f: f['tecnico'], extras=dict(cargo=lambda f: f['cargo'])),
        por_linea=agrupar(repuestos, lambda f: f['linea'] or f'Sin catálogo ({f["linea_id"]})',
                          extras=dict(linea_id=lambda f: f['linea_id'])),
        por_cliente=agrupar(detalle, lambda f: f['cliente'] or f"Cliente {f['cliente_id']}",
                            extras=dict(cliente_id=lambda f: f['cliente_id'])),
        detalle=detalle, avisos=list(avisos))


def obtener(desde, hasta, documentos=None, linea=None, connection_factory=None):
    """Lee el ERP y devuelve el reporte listo. `documentos`: tipos 186xx a incluir."""
    primero, ultimo = validar(desde, hasta)
    conn = _conexion(connection_factory)
    try:
        cur = conn.cursor()
        catalogo = {texto(r['codigo']): texto(r['nombre']) for r in _leer(cur, SUCURSALES_SQL, COMPANY)}
        elegidos = [d for d in (documentos or catalogo) if d in catalogo]
        if not elegidos:
            raise ValueError('Ninguna sucursal de taller válida. Revisa el filtro de sucursal.')
        cargos = {texto(r['codigo']): texto(r['nombre']) for r in _leer(cur, CARGOS_SQL, COMPANY)}
        sql = DETALLE_SQL.format(documentos=','.join('?' for _ in elegidos))
        filas = _leer(cur, sql, COMPANY, VIGENTE, *elegidos, primero, ultimo + timedelta(days=1))
        detalle, avisos = preparar(filas, cargos)
        if linea:
            linea = texto(linea)
            detalle = [f for f in detalle if f['linea_id'] == linea]
            if not detalle:
                avisos.append(f'No hay repuestos facturados de la línea {linea} en el período.')
        datos = resumir(detalle, avisos, catalogo)
        datos.update(desde=primero.isoformat(), hasta=ultimo.isoformat(), linea=linea or None,
                     sucursales={d: catalogo[d] for d in elegidos}, generado=datetime.now())
        return datos
    finally:
        conn.close()   # sin commit: el módulo no escribe nada


# ---------- comparativo entre dos períodos ----------

def _comparar_grupos(grupos_a, grupos_b, extras=()):
    """Une dos listas de grupos por nombre. `a` es el período base y `b` el actual.
    Sin base anterior o con base cero la variación es +100 %, igual que en el
    comparativo de gestiones."""
    from sales_comparison import growth
    vacio = _cerrar(_vacio())
    nombres = {g['nombre'] for g in grupos_a} | {g['nombre'] for g in grupos_b}
    por_nombre_a = {g['nombre']: g for g in grupos_a}
    por_nombre_b = {g['nombre']: g for g in grupos_b}
    filas = []
    for nombre in nombres:
        a, b = por_nombre_a.get(nombre, vacio), por_nombre_b.get(nombre, vacio)
        referencia = por_nombre_b.get(nombre) or por_nombre_a.get(nombre)
        filas.append(dict(nombre=nombre, anterior=a, actual=b,
                          variacion_ingreso=growth(b['ingreso'], a['ingreso']),
                          variacion_margen=growth(b['margen'], a['margen']),
                          **{campo: referencia.get(campo) for campo in extras}))
    return sorted(filas, key=lambda f: (-f['actual']['ingreso'], -f['anterior']['ingreso'], f['nombre']))


def comparar(periodo_anterior, periodo_actual, documentos=None, connection_factory=None):
    """Compara dos períodos del taller: totales, líneas de repuestos y clases de trabajo.

    Cada período es (desde, hasta). Se consulta el ERP una vez por período.
    """
    from sales_comparison import growth
    datos = [obtener(*p, documentos=documentos, connection_factory=connection_factory)
             for p in (periodo_anterior, periodo_actual)]
    a, b = datos
    resumen = {}
    for bloque in ('total', 'servicios', 'repuestos'):
        resumen[bloque] = dict(anterior=a[bloque], actual=b[bloque],
                               variacion_ingreso=growth(b[bloque]['ingreso'], a[bloque]['ingreso']),
                               variacion_margen=growth(b[bloque]['margen'], a[bloque]['margen']))
    return dict(
        periodos=[dict(desde=d['desde'], hasta=d['hasta'], facturas=d['facturas'], ordenes=d['ordenes'],
                       clientes=d['clientes'], total=d['total'], servicios=d['servicios'],
                       repuestos=d['repuestos']) for d in datos],
        resumen=resumen,
        lineas=_comparar_grupos(a['por_linea'], b['por_linea'], extras=('linea_id',)),
        clases=_comparar_grupos(a['por_clase'], b['por_clase']),
        tecnicos=_comparar_grupos(a['por_tecnico'], b['por_tecnico'], extras=('cargo',)),
        sucursales=b['sucursales'], avisos=sorted(set(a['avisos']) | set(b['avisos'])),
        generado=datetime.now())
