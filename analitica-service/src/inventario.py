"""Tablero de inventario, rotación y abastecimiento. SQL Server: solo SELECT.

Criterios acordados con la Gerencia de Logística:

Almacenes
  - Venden (cuentan para dinero y para movimiento): Depósito Central (05494),
    Sucre (05405), La Paz (05406) y Taller Repuestos (05498). El taller factura
    por su propio módulo, pero su salida igual queda en el kardex, así que
    medirlo desde el kardex lo incluye sin tratarlo aparte.
  - Showroom (05495): es exhibición. Para vender hay que traspasar a un almacén
    habilitado, así que cuenta para el dinero inmovilizado pero NO para rotación
    ni para días de inventario: ahí nunca va a haber una venta que medir.
  - Impormaq Santa Cruz (05414): mercadería en consignación de un distribuidor.
    No entra en el tablero; tiene su propio reporte (`consignacion`).
  - Fuera: Central Tarija (05401, en desuso), Alquiler Astra (05493) y
    Taller-Astra (05408).

Movimiento
  - Todo sale del kardex (`ivkardex`), que es la única fuente que recoge por
    igual la venta normal y la del taller: salida = transacción 05605.
  - La fecha de última venta se toma del kardex y no de `ivalmpro.ivapfuve`,
    porque ese campo trae fechas de relleno (555 filas anteriores al año 2000 y
    803 iguales a la fecha de alta) que se leerían como "hace 9.000 días" en vez
    de "nunca se vendió".

Costo de reposición
  - El ERP guarda cada costo en bolivianos y en dólares (`ivapctus` en las
    existencias, `ivkpctus` en el kardex). El costo en bolivianos quedó fijado
    al tipo de cambio del día en que entró la mercadería, así que con la
    devaluación el inventario viejo figura mucho más barato de lo que costaría
    reponerlo hoy.
  - Por eso se informan las dos cosas, como hace la valorización paralela de un
    ERP grande: el costo histórico, que es el que cuadra con la contabilidad, y
    el costo de reposición (costo en dólares por el tipo de cambio vigente). La
    diferencia es resultado por tenencia, no margen comercial: es ganancia por
    una sola vez y se agota al reponer el stock.
  - Ninguno de los dos reemplaza al otro; el histórico no se toca.

Reposición
  - El stock mínimo del ERP está cargado en 54 filas de 55.701, así que no se
    usa: el punto de reposición se calcula con la demanda real.
  - Una línea es de importación o nacional según por dónde entra su mercadería:
    documento 04301 (INGRESO) es importación y 04601 (INGRESO COMPRA LOCAL) es
    nacional. Las diferencias de conteo tienen transacción propia (05504 y
    05601) y quedan excluidas por código, sin inventar umbrales de importe.
  - No existe fecha de pedido en ninguna parte del ERP (la tabla de órdenes de
    compra se abandonó en 2018), así que el plazo de reposición NO se puede
    medir. Lo que sí se mide es el intervalo real entre reposiciones de cada
    línea, que es lo que determina cuánta cobertura necesita.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import logging

log = logging.getLogger('analitica.inventario')
COMPANY = '98101'
ZERO = Decimal('0')

ALMACENES = {
    '05494': dict(nombre='Depósito Central (Tarija)', vende=True),
    '05405': dict(nombre='Sucre', vende=True),
    '05406': dict(nombre='La Paz', vende=True),
    '05498': dict(nombre='Taller Repuestos', vende=True),
    '05495': dict(nombre='Showroom (exhibición)', vende=False),
}
CONSIGNACION = {'05414': 'Impormaq (Santa Cruz)'}
# En desuso o ajenos a la operación comercial; no se reportan.
EXCLUIDOS = {'05401': 'Central Tarija (en desuso)', '05493': 'Alquiler Astra',
             '05408': 'Taller-Astra'}

ALMACENES_QUE_VENDEN = tuple(k for k, v in ALMACENES.items() if v['vende'])
TODOS_LOS_ALMACENES = tuple(ALMACENES)

SALIDA_VENTA = '05605'
ENTRADA_COMPRA = '05502'
DOC_IMPORTACION = '04301'
DOC_NACIONAL = '04601'
# Tramos de antigüedad del stock, en días desde la última venta.
TRAMOS = ((90, 'Hasta 90 días'), (180, '91 a 180 días'), (365, '181 a 365 días'),
          (None, 'Más de un año'))

STOCK_SQL = """
SELECT a.ivapnpro AS producto, a.ivapalma AS almacen, a.ivapstto AS stock,
       a.ivapstdi AS disponible, a.ivapstco AS comprometido,
       a.ivapcubs AS costo_unitario, a.ivapctbs AS costo_total,
       a.ivapctus AS costo_total_usd,
       p.ivprline AS linea, l.ivlidesc AS linea_nombre,
       p.ivprdesc AS descripcion, p.ivprcfab AS codigo_fabrica, p.ivprstat AS estado
FROM ivalmpro a
LEFT JOIN ivproduc p ON p.ivprnpro=a.ivapnpro AND p.ivprofic=a.ivapofic
LEFT JOIN ivlinpro l ON l.ivlicodi=p.ivprline AND l.ivliofic=p.ivprofic
WHERE a.ivapofic=? AND a.ivapstto>0 AND a.ivapalma IN ({almacenes})
"""

# Salidas por venta del período. En el kardex la salida va en negativo, por eso
# se invierte el signo aquí y no en Python.
MOVIMIENTO_SQL = """
SELECT k.ivkpnpro AS producto, k.ivkpalma AS almacen,
       SUM(-k.ivkpcant) AS unidades, SUM(-k.ivkpctmn) AS costo_vendido,
       SUM(-k.ivkpctus) AS costo_vendido_usd,
       COUNT(*) AS salidas, MAX(p.ivprline) AS linea,
       MAX(l.ivlidesc) AS linea_nombre, MAX(p.ivprdesc) AS descripcion,
       MAX(p.ivprcfab) AS codigo_fabrica
FROM ivkardex k
LEFT JOIN ivproduc p ON p.ivprnpro=k.ivkpnpro AND p.ivprofic=k.ivkpofic
LEFT JOIN ivlinpro l ON l.ivlicodi=p.ivprline AND l.ivliofic=p.ivprofic
WHERE k.ivkpofic=? AND k.ivkpctra='05605' AND k.ivkpalma IN ({almacenes})
  AND k.ivkpftra>=? AND k.ivkpftra<?
GROUP BY k.ivkpnpro, k.ivkpalma
"""

# Última venta de cada producto, sin límite de fecha: es lo que contesta
# "cuántos días lleva sin venderse".
ULTIMA_VENTA_SQL = """
SELECT k.ivkpnpro AS producto, MAX(k.ivkpftra) AS ultima
FROM ivkardex k
WHERE k.ivkpofic=? AND k.ivkpctra='05605' AND k.ivkpalma IN ({almacenes})
GROUP BY k.ivkpnpro
"""

# Ingresos por compra, un renglón por línea, documento y día: de aquí salen la
# clasificación importación/nacional y el intervalo entre reposiciones.
INGRESOS_SQL = """
SELECT p.ivprline AS linea, k.ivkptdoc AS documento,
       CONVERT(char(8), k.ivkpftra, 112) AS dia, SUM(k.ivkpctmn) AS costo
FROM ivkardex k
JOIN ivproduc p ON p.ivprnpro=k.ivkpnpro AND p.ivprofic=k.ivkpofic
WHERE k.ivkpofic=? AND k.ivkpcmov='05701' AND k.ivkpctra='05502'
  AND k.ivkpftra>=? AND k.ivkpftra<?
GROUP BY p.ivprline, k.ivkptdoc, CONVERT(char(8), k.ivkpftra, 112)
"""


def _num(valor):
    """Decimal o None. Nunca sustituye por cero un dato que falta."""
    if valor is None:
        return None
    try:
        n = Decimal(str(valor).strip().replace(',', '.'))
    except (InvalidOperation, ValueError):
        return None
    return n if n.is_finite() else None


def _texto(valor):
    return str(valor).strip() if valor is not None else ''


def _codigo(valor, relleno=0):
    texto = _texto(valor)
    return texto.zfill(relleno) if relleno and texto else texto


def _fecha(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def linea_de(fila):
    """Línea agrupada del producto: 45 y 441 se consolidan en STIHL, igual que
    en el comparativo de gestiones y en el tablero de distribuidores."""
    original = _codigo(fila.get('linea')) or 'SIN_LINEA'
    clave = '45' if original in ('45', '441') else original
    if clave == '45':
        return clave, 'STIHL'
    if clave == 'SIN_LINEA':
        return clave, 'Sin catálogo'
    nombre = _texto(fila.get('linea_nombre'))
    return clave, nombre or f'Sin catálogo ({clave})'


def clasificar_lineas(filas):
    """Por línea: de dónde entra su mercadería y cada cuánto se repone.

    `filas` son los ingresos por compra agrupados por línea, documento y día.
    El intervalo es el promedio de días entre reposiciones distintas; con un
    solo ingreso no hay intervalo que medir y se informa None, para que el
    tablero use el valor por omisión en vez de inventar una cifra.
    """
    lineas = {}
    for fila in filas:
        clave, nombre = linea_de(fila)
        costo = _num(fila.get('costo')) or ZERO
        dato = lineas.setdefault(clave, dict(id=clave, nombre=nombre, costo_ingresado=ZERO,
                                             costo_importacion=ZERO, dias=set()))
        dato['costo_ingresado'] += costo
        if _texto(fila.get('documento')) == DOC_IMPORTACION:
            dato['costo_importacion'] += costo
        dia = _texto(fila.get('dia'))
        if dia:
            dato['dias'].add(dia)
    for dato in lineas.values():
        dias = sorted(dato.pop('dias'))
        fechas = [date(int(d[:4]), int(d[4:6]), int(d[6:8])) for d in dias]
        dato['reposiciones'] = len(fechas)
        if len(fechas) > 1:
            dato['intervalo_dias'] = round((fechas[-1] - fechas[0]).days / (len(fechas) - 1))
        else:
            dato['intervalo_dias'] = None
        total = dato['costo_ingresado']
        parte = (dato['costo_importacion'] / total) if total > 0 else None
        dato['parte_importacion'] = parte
        if parte is None:
            dato['origen'] = 'Sin compras en el período'
        elif parte >= Decimal('0.8'):
            dato['origen'] = 'Importación'
        elif parte <= Decimal('0.2'):
            dato['origen'] = 'Nacional'
        else:
            dato['origen'] = 'Mixta'
    return lineas


# Cobertura por omisión, en días, cuando una línea no tiene suficientes
# reposiciones para medir su intervalo. Se puede ajustar desde la pantalla.
COBERTURA_POR_ORIGEN = {'Importación': 150, 'Nacional': 45, 'Mixta': 90,
                        'Sin compras en el período': 90}


def _agrupar_por_producto(filas, clave_valor):
    salida = {}
    for fila in filas:
        producto = _codigo(fila.get('producto'))
        almacen = _codigo(fila.get('almacen'), 5)
        salida.setdefault(producto, {})[almacen] = clave_valor(fila)
    return salida


def cobertura_de(linea, lineas, factor, por_origen):
    """Días de cobertura que se le exigen a una línea.

    Es su intervalo real entre reposiciones, por el factor de seguridad. Si la
    línea no tuvo reposiciones suficientes para medirlo, se usa el valor por
    omisión de su origen, que es un supuesto declarado y no un dato.
    """
    datos = lineas.get(linea) or {}
    intervalo = datos.get('intervalo_dias')
    medido = intervalo is not None
    if not medido:
        intervalo = por_origen.get(datos.get('origen'), por_origen['Mixta'])
    return (Decimal(intervalo) * factor), medido


def armar(stock, movimiento, ultimas, lineas, hoy, desde, hasta,
          factor=Decimal('1'), por_origen=None, cuantos_lentos=10, tipo_cambio=None):
    """Arma el tablero completo a partir de los renglones del ERP.

    `desde`/`hasta` acotan el período de ventas (hasta exclusivo). Todo importe
    está en bolivianos y al costo: es inventario, no venta.
    """
    por_origen = dict(COBERTURA_POR_ORIGEN, **(por_origen or {}))
    dias_periodo = max((hasta - desde).days, 1)

    ultima_venta = {_codigo(f.get('producto')): _fecha(f.get('ultima')) for f in ultimas}
    ventas, datos_de_venta = {}, {}
    for fila in movimiento:
        producto = _codigo(fila.get('producto'))
        almacen = _codigo(fila.get('almacen'), 5)
        unidades = _num(fila.get('unidades')) or ZERO
        costo = _num(fila.get('costo_vendido')) or ZERO
        ventas.setdefault(producto, {})[almacen] = dict(
            unidades=unidades, costo_vendido=costo,
            costo_vendido_usd=_num(fila.get('costo_vendido_usd')) or ZERO,
            salidas=int(fila.get('salidas') or 0))
        # El movimiento también describe el producto: así un quiebre se puede
        # presentar con su nombre y su línea aunque ya no tenga stock.
        datos_de_venta.setdefault(producto, fila)

    productos, almacenes, grupos = {}, {}, {}
    total_dinero, total_vende, total_exhibicion = ZERO, ZERO, ZERO
    total_usd, sin_usd = ZERO, ZERO
    sin_costo = []

    for fila in stock:
        producto = _codigo(fila.get('producto'))
        almacen = _codigo(fila.get('almacen'), 5)
        if almacen not in ALMACENES:
            continue
        unidades = _num(fila.get('stock'))
        costo = _num(fila.get('costo_total'))
        if unidades is None or costo is None:
            sin_costo.append(f'Producto {producto} en almacén {almacen}: stock o costo ilegible.')
            continue
        vende = ALMACENES[almacen]['vende']
        clave, nombre = linea_de(fila)
        venta = ventas.get(producto, {}).get(almacen, {})
        # Sin costo en dólares no hay costo de reposición que calcular para este
        # renglón: se cuenta su importe aparte en vez de valorizarlo a cero.
        costo_usd = _num(fila.get('costo_total_usd'))
        if costo_usd is None or costo_usd < 0:
            sin_usd += costo
            costo_usd = None
        else:
            total_usd += costo_usd

        ficha = productos.setdefault(producto, dict(
            producto=producto, descripcion=_texto(fila.get('descripcion')),
            codigo_fabrica=_texto(fila.get('codigo_fabrica')),
            linea=clave, linea_nombre=nombre,
            descontinuado=_texto(fila.get('estado')) == '05202',
            unidades=ZERO, costo=ZERO, costo_usd=ZERO, disponible=ZERO, comprometido=ZERO,
            unidades_vendidas=ZERO, costo_vendido=ZERO, almacenes={},
            ultima_venta=ultima_venta.get(producto)))
        ficha['unidades'] += unidades
        ficha['costo'] += costo
        ficha['costo_usd'] += costo_usd or ZERO
        ficha['disponible'] += _num(fila.get('disponible')) or ZERO
        ficha['comprometido'] += _num(fila.get('comprometido')) or ZERO
        ficha['almacenes'][almacen] = dict(
            unidades=unidades, costo=costo,
            disponible=_num(fila.get('disponible')) or ZERO,
            costo_unitario=_num(fila.get('costo_unitario')) or ZERO,
            vendidas=venta.get('unidades', ZERO), vende=vende)
        if vende:
            ficha['unidades_vendidas'] += venta.get('unidades', ZERO)
            ficha['costo_vendido'] += venta.get('costo_vendido', ZERO)

        alm = almacenes.setdefault(almacen, dict(
            codigo=almacen, nombre=ALMACENES[almacen]['nombre'], vende=vende,
            costo=ZERO, costo_usd=ZERO, productos=0, costo_vendido=ZERO))
        alm['costo'] += costo
        alm['costo_usd'] += costo_usd or ZERO
        alm['productos'] += 1
        alm['costo_vendido'] += venta.get('costo_vendido', ZERO) if vende else ZERO

        grupo = grupos.setdefault(clave, dict(
            id=clave, nombre=nombre, costo=ZERO, costo_usd=ZERO, costo_en_venta=ZERO,
            costo_en_exhibicion=ZERO, costo_vendido=ZERO, costo_vendido_usd=ZERO,
            productos=set()))
        grupo['costo'] += costo
        grupo['costo_usd'] += costo_usd or ZERO
        grupo['productos'].add(producto)
        if vende:
            grupo['costo_en_venta'] += costo
            grupo['costo_vendido'] += venta.get('costo_vendido', ZERO)
            grupo['costo_vendido_usd'] += venta.get('costo_vendido_usd', ZERO)
            total_vende += costo
        else:
            grupo['costo_en_exhibicion'] += costo
            total_exhibicion += costo
        total_dinero += costo

    # Los productos que se vendieron y hoy están en cero no aparecen en el
    # stock: son quiebres. Se arman como fichas completas, con existencia cero,
    # para que entren igual en la reposición y en los traslados: justamente son
    # los que más falta hacen.
    quiebres, sin_stock = [], {}
    for producto, por_almacen in ventas.items():
        if producto in productos:
            continue
        unidades = sum((v['unidades'] for v in por_almacen.values()), ZERO)
        costo = sum((v['costo_vendido'] for v in por_almacen.values()), ZERO)
        if unidades <= 0:
            continue
        origen = datos_de_venta.get(producto, {})
        clave, nombre = linea_de(origen)
        # Sin existencias no hay costo en ivalmpro: el último costo conocido es
        # el del propio kardex de la venta.
        unitario = (costo / unidades) if unidades > 0 else ZERO
        sin_stock[producto] = dict(
            producto=producto, descripcion=_texto(origen.get('descripcion')),
            codigo_fabrica=_texto(origen.get('codigo_fabrica')),
            linea=clave, linea_nombre=nombre, descontinuado=False,
            unidades=ZERO, costo=ZERO, disponible=ZERO, comprometido=ZERO,
            unidades_vendidas=unidades, costo_vendido=costo,
            ultima_venta=ultima_venta.get(producto),
            almacenes={a: dict(unidades=ZERO, costo=ZERO, disponible=ZERO,
                               costo_unitario=unitario, vendidas=v['unidades'], vende=True)
                       for a, v in por_almacen.items()})
        quiebres.append(dict(
            producto=producto, descripcion=_texto(origen.get('descripcion')),
            codigo_fabrica=_texto(origen.get('codigo_fabrica')),
            linea=clave, linea_nombre=nombre, unidades_vendidas=unidades,
            costo_vendido=costo, costo_unitario=unitario,
            ultima_venta=(ultima_venta.get(producto).isoformat()
                          if ultima_venta.get(producto) else None),
            almacenes=sorted(por_almacen)))
    quiebres.sort(key=lambda q: (-q['costo_vendido'], q['producto']))
    con_demanda = dict(productos, **sin_stock)

    vendido_bs = sum((g['costo_vendido'] for g in grupos.values()), ZERO)
    vendido_usd = sum((g['costo_vendido_usd'] for g in grupos.values()), ZERO)
    return dict(
        periodo=dict(desde=desde.isoformat(), hasta=(hasta - timedelta(days=1)).isoformat(),
                     dias=dias_periodo),
        total=dict(costo=total_dinero, costo_en_venta=total_vende,
                   costo_en_exhibicion=total_exhibicion, costo_usd=total_usd,
                   productos=len(productos), lineas=len(grupos)),
        valorizacion=_valorizacion(total_dinero, total_usd, sin_usd, vendido_bs, vendido_usd,
                                   tipo_cambio),
        almacenes=sorted(almacenes.values(), key=lambda a: -a['costo']),
        lineas=_lineas_con_rotacion(grupos, lineas, dias_periodo, factor, por_origen, tipo_cambio),
        antiguedad=_antiguedad(productos, hoy),
        lentos=_menor_movimiento(productos, hoy, cuantos_lentos),
        reposicion=_reposicion(con_demanda, lineas, dias_periodo, factor, por_origen),
        traslados=_traslados(con_demanda, lineas, dias_periodo, factor, por_origen),
        quiebres=quiebres[:100], quiebres_total=len(quiebres),
        incidencias=sin_costo)


def _tipo_implicito(bs, usd):
    """Tipo de cambio al que quedó fijado un costo: Bs ÷ USD."""
    return (bs / usd) if usd and usd > 0 else None


def _valorizacion(costo_bs, costo_usd, sin_usd, vendido_bs, vendido_usd, tipo_cambio):
    """Costo histórico contra costo de reposición, y lo que los separa.

    El costo histórico quedó fijado al tipo de cambio del día en que entró cada
    mercadería. Multiplicar el costo en dólares por el tipo de cambio vigente da
    lo que costaría reponerla hoy. La diferencia es resultado por tenencia:
    ganancia real, pero por una sola vez, que se agota al reponer el stock. No
    es margen comercial y no debería usarse para fijar precios.

    Sin tipo de cambio no se calcula nada: no se inventa uno.
    """
    if tipo_cambio is None or tipo_cambio <= 0:
        return None
    reposicion = costo_usd * tipo_cambio
    vendido_reposicion = vendido_usd * tipo_cambio
    return dict(
        tipo_cambio=tipo_cambio,
        costo_historico=costo_bs, costo_usd=costo_usd, costo_reposicion=reposicion,
        brecha=reposicion - costo_bs,
        brecha_relativa=((reposicion - costo_bs) / costo_bs) if costo_bs > 0 else None,
        tipo_implicito=_tipo_implicito(costo_bs, costo_usd),
        sin_costo_usd=sin_usd,
        vendido_historico=vendido_bs, vendido_usd=vendido_usd,
        vendido_reposicion=vendido_reposicion,
        tenencia_realizada=vendido_reposicion - vendido_bs,
        tipo_implicito_vendido=_tipo_implicito(vendido_bs, vendido_usd))


def _lineas_con_rotacion(grupos, lineas, dias_periodo, factor, por_origen, tipo_cambio=None):
    """Días de inventario por línea: cuánto dura el stock al ritmo de venta.

    Días = costo del stock en almacenes de venta ÷ costo de venta diario. El
    stock de exhibición se informa aparte y no entra en el cálculo, porque
    desde el showroom no se vende. Una línea sin ventas en el período no tiene
    días de inventario que calcular: se informa None, no un número enorme.
    """
    salida = []
    for grupo in grupos.values():
        vendido = grupo['costo_vendido']
        diario = (vendido / dias_periodo) if vendido > 0 else None
        dias = (grupo['costo_en_venta'] / diario) if diario and diario > 0 else None
        cobertura, medido = cobertura_de(grupo['id'], lineas, factor, por_origen)
        datos = lineas.get(grupo['id']) or {}
        reposicion = (grupo['costo_usd'] * tipo_cambio) if tipo_cambio else None
        salida.append(dict(
            id=grupo['id'], nombre=grupo['nombre'],
            costo=grupo['costo'], costo_en_venta=grupo['costo_en_venta'],
            costo_en_exhibicion=grupo['costo_en_exhibicion'],
            costo_usd=grupo['costo_usd'], costo_reposicion=reposicion,
            brecha=(reposicion - grupo['costo']) if reposicion is not None else None,
            tipo_implicito=_tipo_implicito(grupo['costo'], grupo['costo_usd']),
            costo_vendido=vendido, productos=len(grupo['productos']),
            dias_inventario=dias,
            rotaciones_ano=(Decimal(365) / dias) if dias and dias > 0 else None,
            origen=datos.get('origen', 'Sin compras en el período'),
            intervalo_dias=datos.get('intervalo_dias'),
            reposiciones=datos.get('reposiciones', 0),
            cobertura_dias=cobertura, cobertura_medida=medido))
    salida.sort(key=lambda l: -l['costo'])
    return salida


def _dias_sin_vender(ficha, hoy):
    ultima = ficha.get('ultima_venta')
    return (hoy - ultima).days if ultima else None


def _antiguedad(productos, hoy):
    """Capital inmovilizado por tramo de días desde la última venta."""
    tramos = [dict(limite=limite, nombre=nombre, costo=ZERO, productos=0)
              for limite, nombre in TRAMOS]
    nunca = dict(limite=None, nombre='Nunca se vendió', costo=ZERO, productos=0)
    for ficha in productos.values():
        dias = _dias_sin_vender(ficha, hoy)
        if dias is None:
            destino = nunca
        else:
            destino = next((t for t in tramos if t['limite'] is not None and dias <= t['limite']),
                           tramos[-1])
        destino['costo'] += ficha['costo']
        destino['productos'] += 1
    return [dict(nombre=t['nombre'], costo=t['costo'], productos=t['productos'])
            for t in tramos + [nunca]]


def _menor_movimiento(productos, hoy, cuantos):
    """Los `cuantos` productos de menor movimiento de cada línea.

    Ordena por unidades vendidas en el período y, a igualdad, por capital
    inmovilizado: entre dos productos que no se mueven importa más el caro.
    """
    por_linea = {}
    for ficha in productos.values():
        por_linea.setdefault(ficha['linea'], []).append(ficha)
    salida = []
    for linea, fichas in por_linea.items():
        fichas.sort(key=lambda f: (f['unidades_vendidas'], -f['costo'], f['producto']))
        salida.append(dict(
            linea=linea, linea_nombre=fichas[0]['linea_nombre'],
            productos_en_linea=len(fichas),
            costo_linea=sum((f['costo'] for f in fichas), ZERO),
            productos=[dict(
                producto=f['producto'], descripcion=f['descripcion'],
                codigo_fabrica=f['codigo_fabrica'], unidades=f['unidades'],
                costo=f['costo'], unidades_vendidas=f['unidades_vendidas'],
                descontinuado=f['descontinuado'],
                ultima_venta=f['ultima_venta'].isoformat() if f['ultima_venta'] else None,
                dias_sin_vender=_dias_sin_vender(f, hoy),
                almacenes=sorted(f['almacenes'])) for f in fichas[:cuantos]]))
    salida.sort(key=lambda g: -g['costo_linea'])
    return salida


def _reposicion(productos, lineas, dias_periodo, factor, por_origen):
    """Qué falta reponer: demanda diaria × cobertura contra lo disponible."""
    faltantes = []
    for ficha in productos.values():
        if ficha['unidades_vendidas'] <= 0:
            continue   # sin demanda no hay nada que reponer
        cobertura, medido = cobertura_de(ficha['linea'], lineas, factor, por_origen)
        diaria = ficha['unidades_vendidas'] / dias_periodo
        punto = diaria * cobertura
        disponible = sum((a['disponible'] for a in ficha['almacenes'].values() if a['vende']), ZERO)
        faltan = punto - disponible
        if faltan <= 0:
            continue
        unitario = next((a['costo_unitario'] for a in ficha['almacenes'].values()
                         if a['costo_unitario'] > 0), ZERO)
        faltantes.append(dict(
            producto=ficha['producto'], descripcion=ficha['descripcion'],
            codigo_fabrica=ficha['codigo_fabrica'],
            linea=ficha['linea'], linea_nombre=ficha['linea_nombre'],
            disponible=disponible, demanda_diaria=diaria, cobertura_dias=cobertura,
            cobertura_medida=medido, punto_reposicion=punto, faltan=faltan,
            dias_de_stock=(disponible / diaria) if diaria > 0 else None,
            costo_reposicion=faltan * unitario,
            quiebre=disponible <= 0,
            costo_vendido=ficha['costo_vendido'],
            descontinuado=ficha['descontinuado']))
    # Primero lo que más plata de venta deja descubierta, no lo más numeroso.
    faltantes.sort(key=lambda f: (-f['costo_reposicion'], f['producto']))
    return faltantes


def _traslados(productos, lineas, dias_periodo, factor, por_origen):
    """Qué conviene mover: stock parado en un almacén y demanda en otro.

    En un almacén que vende, el excedente es lo que pasa de su propio punto de
    reposición. En el showroom todo el stock es excedente para este cálculo,
    porque desde ahí no se puede vender: para venderlo hay que traspasarlo.
    """
    sugerencias = []
    for ficha in productos.values():
        cobertura, _ = cobertura_de(ficha['linea'], lineas, factor, por_origen)
        faltan_en, sobran_en = {}, {}
        for almacen, datos in ficha['almacenes'].items():
            if not datos['vende']:
                if datos['disponible'] > 0:
                    sobran_en[almacen] = datos['disponible']
                continue
            diaria = datos['vendidas'] / dias_periodo
            punto = diaria * cobertura
            if punto > datos['disponible']:
                faltan_en[almacen] = punto - datos['disponible']
            elif datos['disponible'] > punto:
                # Excedente es lo que pasa de su propia cobertura: mover eso no
                # desabastece al almacén que lo tiene.
                sobran_en[almacen] = datos['disponible'] - punto
        if not faltan_en or not sobran_en:
            continue
        mover = min(sum(faltan_en.values(), ZERO), sum(sobran_en.values(), ZERO))
        if mover <= 0:
            continue
        unitario = next((a['costo_unitario'] for a in ficha['almacenes'].values()
                         if a['costo_unitario'] > 0), ZERO)
        sugerencias.append(dict(
            producto=ficha['producto'], descripcion=ficha['descripcion'],
            codigo_fabrica=ficha['codigo_fabrica'],
            linea=ficha['linea'], linea_nombre=ficha['linea_nombre'],
            unidades=mover, costo=mover * unitario,
            desde=sorted(sobran_en), hacia=sorted(faltan_en),
            detalle_origen={k: v for k, v in sorted(sobran_en.items())},
            detalle_destino={k: v for k, v in sorted(faltan_en.items())}))
    sugerencias.sort(key=lambda s: (-s['costo'], s['producto']))
    return sugerencias


# --------------------------- consultas al ERP -------------------------------

# Consignación: mercadería nuestra en poder de un distribuidor. Se valoriza al
# costo (lo que nos costó) y al precio de su lista (lo que debería facturar),
# para ver el contraste. El precio puede estar en dólares: se convierte con el
# tipo de cambio que se indique.
CONSIGNACION_SQL = """
SELECT a.ivapnpro AS producto, a.ivapalma AS almacen, a.ivapstto AS stock,
       a.ivapcubs AS costo_unitario, a.ivapctbs AS costo_total,
       p.ivprline AS linea, l.ivlidesc AS linea_nombre, p.ivprdesc AS descripcion,
       p.ivprcfab AS codigo_fabrica, pr.vtdlprec AS precio, pr.vtdlmone AS moneda
FROM ivalmpro a
JOIN ivproduc p ON p.ivprnpro=a.ivapnpro AND p.ivprofic=a.ivapofic
LEFT JOIN ivlinpro l ON l.ivlicodi=p.ivprline AND l.ivliofic=p.ivprofic
LEFT JOIN vtdlipre pr ON pr.vtdlofic=a.ivapofic AND pr.vtdlnpro=a.ivapnpro
     AND pr.vtdlnlis=?
WHERE a.ivapofic=? AND a.ivapalma=? AND a.ivapstto>0
"""

# Diferencias de conteo físico: faltantes salen (05601) y sobrantes entran
# (05504). Es la medida de qué tan fiel es el dato del sistema al depósito.
CONTEOS_SQL = """
SELECT k.ivkpalma AS almacen, YEAR(k.ivkpftra) AS anio, MONTH(k.ivkpftra) AS mes,
       SUM(CASE WHEN k.ivkpcmov='05701' THEN k.ivkpctmn ELSE 0 END) AS sobrantes,
       SUM(CASE WHEN k.ivkpcmov='05702' THEN -k.ivkpctmn ELSE 0 END) AS faltantes,
       COUNT(*) AS ajustes
FROM ivkardex k
WHERE k.ivkpofic=? AND k.ivkpctra IN ('05601','05504')
  AND k.ivkpalma IN ({almacenes}) AND k.ivkpftra>=? AND k.ivkpftra<?
GROUP BY k.ivkpalma, YEAR(k.ivkpftra), MONTH(k.ivkpftra)
"""

# Los ajustes grandes de un solo día: sin ellos a la vista, un asiento de
# regularización se lee como pérdida de mercadería. El 18/1/2025 hay un único
# movimiento de 1,66 millones con glosa "INV" que por sí solo es la mayor parte
# del total, y presentar ese total sin su contexto seria enganoso.
EVENTOS_CONTEO_SQL = """
SELECT TOP 15 CONVERT(char(10), k.ivkpftra, 23) AS fecha, k.ivkpalma AS almacen,
       k.ivkpcmov AS movimiento, COUNT(*) AS ajustes,
       SUM(ABS(k.ivkpctmn)) AS importe, MAX(k.ivkpglos) AS glosa
FROM ivkardex k
WHERE k.ivkpofic=? AND k.ivkpctra IN ('05601','05504')
  AND k.ivkpalma IN ({almacenes}) AND k.ivkpftra>=? AND k.ivkpftra<?
GROUP BY CONVERT(char(10), k.ivkpftra, 23), k.ivkpalma, k.ivkpcmov
ORDER BY SUM(ABS(k.ivkpctmn)) DESC
"""

TIPO_DE_CAMBIO_SQL = """
SELECT TOP 1 tpcoficial AS oficial, tpcventa AS venta, tpcfecha AS fecha
FROM cobtcamb ORDER BY tpcfecha DESC
"""


def _leer(cur, sql, *parametros):
    cur.execute(sql, *parametros)
    columnas = [c[0] for c in cur.description]
    return [dict(zip(columnas, fila)) for fila in cur.fetchall()]


def _marcas(valores):
    return ','.join('?' for _ in valores)


def _periodo(meses, hoy):
    """Período de ventas: `meses` meses hacia atrás desde hoy, hasta exclusivo."""
    meses = max(1, min(int(meses), 60))
    hasta = hoy + timedelta(days=1)
    anio, mes = hoy.year, hoy.month - meses
    while mes <= 0:
        anio, mes = anio - 1, mes + 12
    dia = min(hoy.day, 28)
    return date(anio, mes, dia), hasta


def obtener(meses=12, factor=Decimal('1'), por_origen=None, cuantos_lentos=10,
            hoy=None, tipo_cambio=None, connection_factory=None):
    """Consulta el ERP y devuelve el tablero completo.

    `tipo_cambio` valoriza el costo de reposición. Si no se indica se usa el
    último del ERP (`cobtcamb`); para comparar con otro criterio, por ejemplo el
    paralelo que usa el comparativo de gestiones, se pasa el que corresponda.
    """
    hoy = hoy or date.today()
    desde, hasta = _periodo(meses, hoy)
    if connection_factory is None:
        from db import get_connection
        connection_factory = get_connection
    conn = connection_factory()
    try:
        cur = conn.cursor()
        todos, venden = TODOS_LOS_ALMACENES, ALMACENES_QUE_VENDEN
        stock = _leer(cur, STOCK_SQL.format(almacenes=_marcas(todos)), COMPANY, *todos)
        movimiento = _leer(cur, MOVIMIENTO_SQL.format(almacenes=_marcas(venden)),
                           COMPANY, *venden, desde, hasta)
        ultimas = _leer(cur, ULTIMA_VENTA_SQL.format(almacenes=_marcas(venden)), COMPANY, *venden)
        # La clasificación y el intervalo de reposición necesitan más historia
        # que el período de ventas: con un año, una línea que se repone cada
        # ocho meses tendría un solo ingreso y no habría intervalo que medir.
        desde_ingresos, _ = _periodo(max(meses, 36), hoy)
        ingresos = _leer(cur, INGRESOS_SQL, COMPANY, desde_ingresos, hasta)
        tipo_cambio, fecha_tc, aviso_tc = _tipo_de_cambio(cur, tipo_cambio)
    finally:
        conn.close()   # sin commit: el módulo no escribe nada
    lineas = clasificar_lineas(ingresos)
    datos = armar(stock, movimiento, ultimas, lineas, hoy, desde, hasta,
                  factor=factor, por_origen=por_origen, cuantos_lentos=cuantos_lentos,
                  tipo_cambio=tipo_cambio)
    datos['parametros'] = dict(
        meses=meses, factor=factor, cuantos_lentos=cuantos_lentos,
        almacenes_que_venden=[dict(codigo=c, nombre=ALMACENES[c]['nombre']) for c in venden],
        almacenes_de_exhibicion=[dict(codigo=c, nombre=ALMACENES[c]['nombre'])
                                 for c in todos if not ALMACENES[c]['vende']],
        almacenes_excluidos=[dict(codigo=c, nombre=n) for c, n in sorted(EXCLUIDOS.items())],
        cobertura_por_origen=dict(COBERTURA_POR_ORIGEN, **(por_origen or {})),
        historia_de_ingresos=desde_ingresos.isoformat(),
        tipo_cambio=tipo_cambio, tipo_cambio_fecha=fecha_tc, aviso_tipo_cambio=aviso_tc,
        generado=datetime.now().isoformat(timespec='seconds'))
    return datos


def _tipo_de_cambio(cur, indicado=None):
    """El tipo de cambio a usar, de qué fecha sale y qué falló si no se pudo leer.

    Es un dato auxiliar: hace falta para el costo de reposición, no para el
    inventario en sí. Si no se puede leer —por ejemplo si al usuario del ERP le
    falta permiso sobre `cobtcamb`— el tablero igual se arma y solo queda sin
    esa parte, con el motivo a la vista. Lo que indique la pantalla manda sobre
    lo que diga el ERP.
    """
    if indicado is not None and indicado > 0:
        return indicado, 'indicado en pantalla', None
    try:
        filas = _leer(cur, TIPO_DE_CAMBIO_SQL)
    except Exception as exc:
        log.warning('No se pudo leer el tipo de cambio del ERP: %s', exc)
        return None, None, str(exc)[:300]
    if not filas:
        return None, None, 'La tabla de tipos de cambio del ERP no tiene registros.'
    fecha = _fecha(filas[0].get('fecha'))
    return _num(filas[0].get('oficial')), (fecha.isoformat() if fecha else None), None


def consignacion(almacen='05414', lista=2, tipo_cambio=None, connection_factory=None):
    """Mercadería en consignación, al costo y al precio de lista.

    El contraste entre ambos es el margen que está en poder del distribuidor.
    Un producto sin precio en la lista se informa aparte: no se le inventa uno.
    """
    if almacen not in CONSIGNACION:
        raise ValueError('Ese almacén no es de consignación.')
    if connection_factory is None:
        from db import get_connection
        connection_factory = get_connection
    conn = connection_factory()
    try:
        cur = conn.cursor()
        filas = _leer(cur, CONSIGNACION_SQL, int(lista), COMPANY, almacen)
        tipo_cambio, _, aviso = _tipo_de_cambio(cur, tipo_cambio)
    finally:
        conn.close()
    if tipo_cambio is None or tipo_cambio <= 0:
        raise ValueError('Falta el tipo de cambio para valorizar los precios en dólares.'
                         + (f' {aviso}' if aviso else ''))
    productos, sin_precio = [], []
    total_costo, total_precio = ZERO, ZERO
    for fila in filas:
        unidades = _num(fila.get('stock')) or ZERO
        costo = _num(fila.get('costo_total')) or ZERO
        precio_unitario = _num(fila.get('precio'))
        moneda = _texto(fila.get('moneda'))
        clave, nombre = linea_de(fila)
        if precio_unitario is None or precio_unitario <= 0:
            sin_precio.append(dict(producto=_codigo(fila.get('producto')),
                                   descripcion=_texto(fila.get('descripcion')),
                                   codigo_fabrica=_texto(fila.get('codigo_fabrica')),
                                   unidades=unidades, costo=costo))
            precio = None
        else:
            if moneda == '90102':      # dólares
                precio_unitario = precio_unitario * tipo_cambio
            precio = precio_unitario * unidades
            total_precio += precio
        total_costo += costo
        productos.append(dict(
            producto=_codigo(fila.get('producto')), descripcion=_texto(fila.get('descripcion')),
            codigo_fabrica=_texto(fila.get('codigo_fabrica')),
            linea=clave, linea_nombre=nombre, unidades=unidades, costo=costo,
            precio=precio, margen=(precio - costo) if precio is not None else None))
    productos.sort(key=lambda p: -p['costo'])
    return dict(almacen=almacen, nombre=CONSIGNACION[almacen], lista=int(lista),
                tipo_cambio=tipo_cambio, productos=productos,
                total_costo=total_costo, total_precio=total_precio,
                margen=total_precio - sum((p['costo'] for p in productos
                                           if p['precio'] is not None), ZERO),
                sin_precio=sin_precio,
                generado=datetime.now().isoformat(timespec='seconds'))


def exactitud(meses=24, hoy=None, connection_factory=None):
    """Diferencias de conteo físico por mes y almacén.

    Faltante y sobrante se informan por separado y en valor absoluto: netearlos
    escondería el problema, porque un faltante de 10.000 y un sobrante de 9.000
    no son un descuadre de 1.000, son dos errores.
    """
    hoy = hoy or date.today()
    desde, hasta = _periodo(meses, hoy)
    if connection_factory is None:
        from db import get_connection
        connection_factory = get_connection
    conn = connection_factory()
    try:
        cur = conn.cursor()
        filas = _leer(cur, CONTEOS_SQL.format(almacenes=_marcas(TODOS_LOS_ALMACENES)),
                      COMPANY, *TODOS_LOS_ALMACENES, desde, hasta)
        eventos = _leer(cur, EVENTOS_CONTEO_SQL.format(almacenes=_marcas(TODOS_LOS_ALMACENES)),
                        COMPANY, *TODOS_LOS_ALMACENES, desde, hasta)
    finally:
        conn.close()
    meses_datos, por_almacen = {}, {}
    for fila in filas:
        almacen = _codigo(fila.get('almacen'), 5)
        clave = f"{int(fila['anio']):04d}-{int(fila['mes']):02d}"
        faltantes = _num(fila.get('faltantes')) or ZERO
        sobrantes = _num(fila.get('sobrantes')) or ZERO
        ajustes = int(fila.get('ajustes') or 0)
        for destino, llave in ((meses_datos, clave), (por_almacen, almacen)):
            dato = destino.setdefault(llave, dict(faltantes=ZERO, sobrantes=ZERO, ajustes=0))
            dato['faltantes'] += faltantes
            dato['sobrantes'] += sobrantes
            dato['ajustes'] += ajustes
    return dict(
        desde=desde.isoformat(), hasta=(hasta - timedelta(days=1)).isoformat(),
        meses=[dict(mes=k, **v) for k, v in sorted(meses_datos.items())],
        almacenes=[dict(codigo=k, nombre=ALMACENES.get(k, {}).get('nombre', k), **v)
                   for k, v in sorted(por_almacen.items())],
        eventos=[dict(fecha=_texto(e.get('fecha')),
                      almacen=_codigo(e.get('almacen'), 5),
                      almacen_nombre=ALMACENES.get(_codigo(e.get('almacen'), 5), {})
                                              .get('nombre', _codigo(e.get('almacen'), 5)),
                      sentido=('Sobrante' if _texto(e.get('movimiento')) == '05701'
                               else 'Faltante'),
                      ajustes=int(e.get('ajustes') or 0),
                      importe=_num(e.get('importe')) or ZERO,
                      glosa=_texto(e.get('glosa'))) for e in eventos],
        total_faltantes=sum((v['faltantes'] for v in por_almacen.values()), ZERO),
        total_sobrantes=sum((v['sobrantes'] for v in por_almacen.values()), ZERO),
        total_ajustes=sum(v['ajustes'] for v in por_almacen.values()))
