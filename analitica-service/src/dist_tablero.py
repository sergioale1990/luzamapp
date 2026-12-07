"""Cálculos del tablero de distribuidores. Funciones puras sobre el resumen
mensual (dist_ventas_mes) y la cartera: no consultan ninguna base.

Segmentación (qué distribuidor fortalecer, cuál está consolidado, cuál se
está perdiendo). Se calcula sobre meses COMPLETOS y no depende del período
elegido en pantalla, para que un distribuidor no cambie de segmento al mover
los filtros. Con "12m" = últimos 12 meses completos y "12m previos" = los 12
anteriores a esos:

  SIN_COMPRAS     sin ventas en los últimos 24 meses.
  EN_RIESGO       compraba y dejó de hacerlo (sin compras en los últimos
                  MESES_SIN_COMPRA meses, o nada en 12m habiendo comprado en
                  12m previos), o sus ventas 12m cayeron CAIDA_RIESGO o más
                  frente a 12m previos.
  CONSOLIDADO     compró en MESES_CONSOLIDADO o más de los últimos 12 meses y
                  sus ventas 12m alcanzan la mediana de los que compran.
  POR_FORTALECER  el resto: compra, pero de forma irregular o por poco monto.
"""
from decimal import Decimal
from statistics import median

import cartera

ZERO = Decimal('0')
REGLAS = dict(CAIDA_RIESGO=Decimal('0.40'), MESES_SIN_COMPRA=4, MESES_CONSOLIDADO=8)
SEGMENTOS = {
    'CONSOLIDADO': 'Consolidado',
    'POR_FORTALECER': 'Por fortalecer',
    'EN_RIESGO': 'En riesgo',
    'SIN_COMPRAS': 'Sin compras',
}


# ---------- meses ----------

def validar_mes(texto, nombre):
    texto = str(texto or '').strip()
    try:
        anio, mes = int(texto[:4]), int(texto[5:7])
        if len(texto) != 7 or texto[4] != '-' or not 1 <= mes <= 12 or anio < 2000:
            raise ValueError
    except ValueError:
        raise ValueError(f'{nombre}: usa el formato AAAA-MM.') from None
    return texto


def sumar_meses(mes, n):
    total = int(mes[:4]) * 12 + int(mes[5:7]) - 1 + n
    return f'{total // 12:04d}-{total % 12 + 1:02d}'


def rango(desde, hasta):
    meses, m = [], desde
    while m <= hasta:
        meses.append(m)
        m = sumar_meses(m, 1)
    return meses


def razon(valor, base):
    return valor / base if base else None


def variacion(actual, anterior):
    """Variación porcentual. Sin base positiva no hay porcentaje que informar.

    Con las devoluciones netas una base puede quedar en cero o en negativo (se
    devolvió más de lo vendido, o el margen fue negativo); dividir por ella
    daría un porcentaje con el signo invertido, así que se informa n.a.
    """
    return (actual - anterior) / anterior if anterior > 0 else None


# ---------- segmentación ----------

def segmentar(ventas_por_mes, ultimo_mes_completo, mediana_12m):
    """ventas_por_mes: {mes: ventas} de un distribuidor. Devuelve el segmento y por qué."""
    m12 = rango(sumar_meses(ultimo_mes_completo, -11), ultimo_mes_completo)
    p12 = rango(sumar_meses(ultimo_mes_completo, -23), sumar_meses(ultimo_mes_completo, -12))
    v12 = sum((ventas_por_mes.get(m, ZERO) for m in m12), ZERO)
    v12p = sum((ventas_por_mes.get(m, ZERO) for m in p12), ZERO)
    meses_con_compra = sum(1 for m in m12 if ventas_por_mes.get(m, ZERO) > 0)
    con_compra = sorted(m for m, v in ventas_por_mes.items() if v > 0 and m <= ultimo_mes_completo)
    ultima = con_compra[-1] if con_compra else None
    recientes = m12[-REGLAS['MESES_SIN_COMPRA']:]
    compro_reciente = any(ventas_por_mes.get(m, ZERO) > 0 for m in recientes)
    cambio = variacion(v12, v12p)
    base = dict(ventas_12m=v12, ventas_12m_previos=v12p, variacion_12m=cambio,
                meses_con_compra=meses_con_compra, ultima_compra=ultima)

    if v12 <= 0 and v12p <= 0:
        return dict(base, segmento='SIN_COMPRAS', motivo='Sin compras en los últimos 24 meses')
    if v12 <= 0:
        return dict(base, segmento='EN_RIESGO', motivo=f'Dejó de comprar: última compra en {ultima}')
    if not compro_reciente:
        return dict(base, segmento='EN_RIESGO',
                    motivo=f"Sin compras en los últimos {REGLAS['MESES_SIN_COMPRA']} meses (última: {ultima})")
    if cambio is not None and cambio <= -REGLAS['CAIDA_RIESGO']:
        return dict(base, segmento='EN_RIESGO', motivo=f'Ventas de 12 meses cayeron {abs(cambio):.0%}')
    if meses_con_compra >= REGLAS['MESES_CONSOLIDADO'] and v12 >= mediana_12m:
        return dict(base, segmento='CONSOLIDADO', motivo=f'Compra en {meses_con_compra} de 12 meses, sobre la mediana')
    if meses_con_compra < REGLAS['MESES_CONSOLIDADO']:
        return dict(base, segmento='POR_FORTALECER', motivo=f'Compra irregular: {meses_con_compra} de 12 meses')
    return dict(base, segmento='POR_FORTALECER', motivo='Compra constante pero bajo la mediana de ventas')


# ---------- tablero ----------

def _nuevo():
    return dict(ventas=ZERO, margen=ZERO, ventas_sin_costo=ZERO)


def _sumar(destino, fila):
    for campo in ('ventas', 'margen', 'ventas_sin_costo'):
        destino[campo] += fila[campo]


def _cerrar(grupo, **extra):
    """Añade % de margen. El % se calcula solo sobre las ventas que tienen costo."""
    con_costo = grupo['ventas'] - grupo['ventas_sin_costo']
    return dict(grupo, margen_pct=razon(grupo['margen'], con_costo), **extra)


def construir(filas, totales, distribuidores, desde, hasta, hoy_mes, sucursal=None, asesor=None, ciudad=None):
    """filas: dicts de dist_ventas_mes; totales: {(mes, almacen): ventas};
    distribuidores: cartera activa (cartera.listar_distribuidores)."""
    if desde > hasta:
        raise ValueError('El mes inicial es posterior al final.')
    ultimo_completo = sumar_meses(hoy_mes, -1)
    cartera_total = {d['codigo']: d for d in distribuidores}

    # Segmentos: sobre toda la cartera, sin filtros (ver docstring).
    por_cliente_mes = {c: {} for c in cartera_total}
    for f in filas:
        if f['codigo_cliente'] in por_cliente_mes:
            meses = por_cliente_mes[f['codigo_cliente']]
            meses[f['mes']] = meses.get(f['mes'], ZERO) + f['ventas']
    inicio_12m = sumar_meses(ultimo_completo, -11)
    v12 = {c: sum((v for m, v in meses.items() if inicio_12m <= m <= ultimo_completo), ZERO)
           for c, meses in por_cliente_mes.items()}
    positivos = [v for v in v12.values() if v > 0]
    mediana = Decimal(str(median(positivos))) if positivos else ZERO
    segmentos = {c: segmentar(por_cliente_mes[c], ultimo_completo, mediana) for c in cartera_total}

    seleccion = {c: d for c, d in cartera_total.items()
                 if (not sucursal or d['sucursal'] == sucursal) and (not asesor or d['asesor'] == asesor)
                 and (not ciudad or d['ciudad'] == ciudad)}
    meses_periodo = set(rango(desde, hasta))
    n = len(meses_periodo)
    anterior = set(rango(sumar_meses(desde, -12), sumar_meses(hasta, -12)))
    previo = set(rango(sumar_meses(desde, -n), sumar_meses(hasta, -n)))

    total, total_anterior, total_previo = _nuevo(), _nuevo(), _nuevo()
    serie, por_dist, por_dist_anterior, por_linea = {}, {}, {}, {}
    fuera = {}   # ventas hechas en una sucursal distinta a la asignada
    for f in filas:
        d = seleccion.get(f['codigo_cliente'])
        if not d:
            continue
        _sumar(serie.setdefault(f['mes'], _nuevo()), f)
        if f['mes'] in anterior:
            _sumar(total_anterior, f)
            _sumar(por_dist_anterior.setdefault(d['codigo'], _nuevo()), f)
        if f['mes'] in previo:
            _sumar(total_previo, f)
        if f['mes'] in meses_periodo:
            _sumar(total, f)
            _sumar(por_dist.setdefault(d['codigo'], _nuevo()), f)
            linea = por_linea.setdefault(f['linea_id'], dict(_nuevo(), id=f['linea_id'], nombre=f['linea_nombre']))
            _sumar(linea, f)
            if cartera.ALMACEN_A_SUCURSAL.get(f['almacen']) != d['sucursal']:
                fuera[d['codigo']] = fuera.get(d['codigo'], ZERO) + f['ventas']

    def agrupar(campo):
        grupos = {}
        for c, d in seleccion.items():
            g = grupos.setdefault(d[campo], dict(_nuevo(), nombre=d[campo], distribuidores=0, con_compra=0,
                                                ventas_anterior=ZERO, en_riesgo=0))
            g['distribuidores'] += 1
            g['en_riesgo'] += 1 if segmentos[c]['segmento'] == 'EN_RIESGO' else 0
            if c in por_dist:
                _sumar(g, por_dist[c])
                g['con_compra'] += 1 if por_dist[c]['ventas'] > 0 else 0
            g['ventas_anterior'] += por_dist_anterior.get(c, _nuevo())['ventas']
        salida = [_cerrar(g, variacion=variacion(g['ventas'], g['ventas_anterior']),
                          participacion=razon(g['ventas'], total['ventas'])) for g in grupos.values()]
        return sorted(salida, key=lambda g: (-g['ventas'], g['nombre']))

    tabla = []
    for c, d in seleccion.items():
        actual = por_dist.get(c, _nuevo())
        previa = por_dist_anterior.get(c, _nuevo())['ventas']
        tabla.append(_cerrar(actual, codigo=c, nombre=d['nombre'], ciudad=d['ciudad'], asesor=d['asesor'],
                             sucursal=d['sucursal'], observacion=d['observacion'], ventas_anterior=previa,
                             variacion=variacion(actual['ventas'], previa),
                             participacion=razon(actual['ventas'], total['ventas']),
                             fuera_de_sucursal=fuera.get(c, ZERO), **segmentos[c]))
    tabla.sort(key=lambda r: (-r['ventas'], r['nombre']))

    resumen_segmentos = []
    for clave, nombre in SEGMENTOS.items():
        miembros = [r for r in tabla if r['segmento'] == clave]
        resumen_segmentos.append(dict(clave=clave, nombre=nombre, distribuidores=len(miembros),
                                      ventas=sum((r['ventas'] for r in miembros), ZERO),
                                      ventas_12m=sum((r['ventas_12m'] for r in miembros), ZERO)))

    # Participación: solo tiene sentido contra ventas totales de la(s) sucursal(es) completas.
    participacion = None
    if not asesor and not ciudad:
        almacenes = [cartera.SUCURSALES[sucursal]['almacen']] if sucursal else list(cartera.ALMACEN_A_SUCURSAL)
        ventas_totales = sum((v for (m, a), v in totales.items() if m in meses_periodo and a in almacenes), ZERO)
        participacion = razon(total['ventas'], ventas_totales)

    lineas = sorted(por_linea.values(), key=lambda l: (-l['ventas'], l['nombre']))
    principales = [_cerrar(l, participacion=razon(l['ventas'], total['ventas'])) for l in lineas[:10]]
    if len(lineas) > 10:
        otras = _nuevo()
        for l in lineas[10:]:
            _sumar(otras, l)
        principales.append(_cerrar(otras, id='OTRAS', nombre=f'Otras {len(lineas) - 10} líneas',
                                   participacion=razon(otras['ventas'], total['ventas'])))

    meses_serie = rango(min(sumar_meses(hasta, -23), desde), hasta)
    # Antes del primer mes cargado no hay "año anterior" con qué comparar: va vacío, no cero.
    primer_mes = min((f['mes'] for f in filas), default=None)
    return dict(
        periodo=dict(desde=desde, hasta=hasta, meses=n, mes_en_curso=hoy_mes if hoy_mes in meses_periodo else None,
                     ultimo_mes_completo=ultimo_completo),
        indicadores=dict(_cerrar(total), ventas_anterior=total_anterior['ventas'],
                         variacion_anual=variacion(total['ventas'], total_anterior['ventas']),
                         ventas_previo=total_previo['ventas'],
                         variacion_previo=variacion(total['ventas'], total_previo['ventas']),
                         margen_anterior=total_anterior['margen'],
                         variacion_margen=variacion(total['margen'], total_anterior['margen']),
                         cobertura_costo=razon(total['ventas'] - total['ventas_sin_costo'], total['ventas']),
                         distribuidores=len(seleccion), con_compra=sum(1 for r in tabla if r['ventas'] > 0),
                         participacion=participacion,
                         fuera_de_sucursal=sum(fuera.values(), ZERO)),
        segmentos=resumen_segmentos,
        serie=[dict(mes=m, en_periodo=m in meses_periodo, parcial=m == hoy_mes,
                    ventas=serie.get(m, _nuevo())['ventas'], margen=serie.get(m, _nuevo())['margen'],
                    ventas_anterior=(serie.get(sumar_meses(m, -12), _nuevo())['ventas']
                                     if primer_mes and sumar_meses(m, -12) >= primer_mes else None))
               for m in meses_serie],
        por_sucursal=agrupar('sucursal'), por_asesor=agrupar('asesor'), por_ciudad=agrupar('ciudad'),
        por_linea=principales, distribuidores=tabla,
        reglas=dict(caida_riesgo=REGLAS['CAIDA_RIESGO'], meses_sin_compra=REGLAS['MESES_SIN_COMPRA'],
                    meses_consolidado=REGLAS['MESES_CONSOLIDADO'], mediana_12m=mediana),
        filtros=dict(sucursales=sorted({d['sucursal'] for d in cartera_total.values()}),
                     asesores=sorted({(d['asesor'], d['sucursal']) for d in cartera_total.values()}),
                     ciudades=sorted({d['ciudad'] for d in cartera_total.values()})),
    )


def detalle(filas, distribuidor, desde, hasta, hoy_mes, nombres_vendedores):
    """Ficha de un distribuidor: historia mensual, líneas y quién le vendió."""
    meses_periodo = set(rango(desde, hasta))
    serie, lineas, vendedores, sucursales = {}, {}, {}, {}
    for f in filas:
        if f['codigo_cliente'] != distribuidor['codigo']:
            continue
        _sumar(serie.setdefault(f['mes'], _nuevo()), f)
        if f['mes'] in meses_periodo:
            _sumar(lineas.setdefault(f['linea_id'], dict(_nuevo(), nombre=f['linea_nombre'])), f)
            nombre = nombres_vendedores.get(f['vendedor'])
            etiqueta = nombre or f"Vendedor {f['vendedor']}"
            _sumar(vendedores.setdefault(etiqueta, dict(_nuevo(), nombre=etiqueta)), f)
            suc = cartera.ALMACEN_A_SUCURSAL.get(f['almacen'], f['almacen'])
            _sumar(sucursales.setdefault(suc, dict(_nuevo(), nombre=suc)), f)
    total = sum((l['ventas'] for l in lineas.values()), ZERO)

    def ordenar(grupos):
        return sorted((_cerrar(g, participacion=razon(g['ventas'], total)) for g in grupos.values()),
                      key=lambda g: -g['ventas'])
    return dict(distribuidor=distribuidor,
                serie=[dict(mes=m, parcial=m == hoy_mes, en_periodo=m in meses_periodo,
                            ventas=serie.get(m, _nuevo())['ventas'], margen=serie.get(m, _nuevo())['margen'])
                       for m in rango(min(sumar_meses(hasta, -23), desde), hasta)],
                lineas=ordenar(lineas), vendedores=ordenar(vendedores), sucursales=ordenar(sucursales))
