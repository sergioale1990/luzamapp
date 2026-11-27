"""Excel del reporte de taller. Mismo estilo que los demás reportes del sistema."""
from decimal import Decimal

from sales_comparison import atomic_write

AZUL = '17365D'
MONEDA = '#,##0.00'
PORCENTAJE = '0.00%'


def _valor(v):
    if isinstance(v, Decimal):
        return float(v)
    return 'n.a.' if v is None else v


def _hoja(wb, nombre, encabezados, filas, moneda=(), porcentaje=(), anchos=None):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    sh = wb.create_sheet(nombre)
    sh.append(encabezados)
    for fila in filas:
        sh.append([_valor(v) for v in fila])
        for c in sh[sh.max_row]:
            if isinstance(c.value, str):
                c.data_type = 's'   # nunca interpretar el texto del ERP como fórmula
    for c in sh[1]:
        c.font = Font(name='Calibri', bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor=AZUL)
        c.alignment = Alignment(wrap_text=True, vertical='center')
    sh.row_dimensions[1].height = 30
    for i in range(1, len(encabezados) + 1):
        sh.column_dimensions[get_column_letter(i)].width = (anchos or {}).get(i, 18)
    for fila in sh.iter_rows(min_row=2):
        for col in moneda:
            fila[col - 1].number_format = MONEDA
        for col in porcentaje:
            fila[col - 1].number_format = PORCENTAJE
    sh.freeze_panes = 'A2'
    if filas:
        sh.auto_filter.ref = sh.dimensions
    sh.sheet_view.showGridLines = False
    sh.page_setup.orientation = 'landscape'
    sh.sheet_properties.pageSetUpPr.fitToPage = True
    sh.page_setup.fitToWidth = 1
    sh.page_setup.fitToHeight = 0
    sh.print_title_rows = '1:1'
    return sh


def _grupo(filas, columnas=('nombre', 'renglones', 'ingreso', 'costo', 'margen', 'margen_pct')):
    return [[g.get(c) for c in columnas] for g in filas]


ENCABEZADO_GRUPO = ['Concepto', 'Renglones', 'Ingreso sin IVA Bs', 'Costo Bs', 'Margen Bs', '% margen']
FORMATO_GRUPO = dict(moneda=(3, 4, 5), porcentaje=(6,), anchos={1: 40})


def exportar(datos, ruta):
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    t, s, r = datos['total'], datos['servicios'], datos['repuestos']

    _hoja(wb, 'Resumen', ['Indicador', 'Mano de obra', 'Repuestos', 'Total'], [
        ['Ingreso bruto Bs', s['bruto'], r['bruto'], t['bruto']],
        ['Descuentos Bs', s['descuento'], r['descuento'], t['descuento']],
        ['Venta neta Bs (con IVA)', s['neto'], r['neto'], t['neto']],
        ['IVA Bs', s['iva'], r['iva'], t['iva']],
        ['Ingreso sin IVA Bs', s['ingreso'], r['ingreso'], t['ingreso']],
        ['Costo Bs', s['costo'], r['costo'], t['costo']],
        ['Margen de contribución Bs', s['margen'], r['margen'], t['margen']],
        ['% margen sobre ingreso', s['margen_pct'], r['margen_pct'], t['margen_pct']],
        ['Renglones facturados', s['renglones'], r['renglones'], t['renglones']],
    ], moneda=(2, 3, 4), anchos={1: 32})
    hoja = wb['Resumen']
    for col in (2, 3, 4):
        hoja.cell(9, col).number_format = PORCENTAJE
        hoja.cell(10, col).number_format = '0'
    for fila in ([''], ['Facturas', datos['facturas']], ['Órdenes de trabajo', datos['ordenes']],
                 ['Facturas sin orden de trabajo', datos['facturas_sin_orden']],
                 ['Clientes atendidos', datos['clientes']]):
        hoja.append(fila)

    meses = [[g['nombre'],
              datos['por_mes_servicios'].get(g['nombre'], {}).get('ingreso', 0),
              datos['por_mes_servicios'].get(g['nombre'], {}).get('margen', 0),
              datos['por_mes_repuestos'].get(g['nombre'], {}).get('ingreso', 0),
              datos['por_mes_repuestos'].get(g['nombre'], {}).get('costo', 0),
              datos['por_mes_repuestos'].get(g['nombre'], {}).get('margen', 0),
              g['ingreso'], g['margen'], g['margen_pct']] for g in datos['por_mes']]
    _hoja(wb, 'Por mes', ['Mes', 'Ingreso mano de obra', 'Margen mano de obra', 'Ingreso repuestos',
                          'Costo repuestos', 'Margen repuestos', 'Ingreso total', 'Margen total', '% margen'],
          meses, moneda=(2, 3, 4, 5, 6, 7, 8), porcentaje=(9,), anchos={1: 12})

    _hoja(wb, 'Por clase de trabajo', ENCABEZADO_GRUPO, _grupo(datos['por_clase']), **FORMATO_GRUPO)
    _hoja(wb, 'Por sucursal', ENCABEZADO_GRUPO, _grupo(datos['por_sucursal']), **FORMATO_GRUPO)

    _hoja(wb, 'Por técnico', ['Técnico', 'Cargo', 'Servicios', 'Ingreso sin IVA Bs', 'Margen Bs'],
          [[g['nombre'], g.get('cargo', ''), g['renglones'], g['ingreso'], g['margen']] for g in datos['por_tecnico']],
          moneda=(4, 5), anchos={1: 32, 2: 22})

    _hoja(wb, 'Por línea', ['Código línea', 'Línea', 'Renglones', 'Cantidad', 'Ingreso sin IVA Bs',
                            'Costo Bs', 'Margen Bs', '% margen'],
          [[g.get('linea_id', ''), g['nombre'], g['renglones'], g['cantidad'], g['ingreso'], g['costo'],
            g['margen'], g['margen_pct']] for g in datos['por_linea']],
          moneda=(5, 6, 7), porcentaje=(8,), anchos={1: 14, 2: 38})

    _hoja(wb, 'Por cliente', ['Código', 'Cliente', 'Renglones', 'Ingreso sin IVA Bs', 'Costo Bs',
                              'Margen Bs', '% margen'],
          [[g.get('cliente_id', ''), g['nombre'], g['renglones'], g['ingreso'], g['costo'], g['margen'],
            g['margen_pct']] for g in datos['por_cliente']],
          moneda=(4, 5, 6), porcentaje=(7,), anchos={1: 12, 2: 40})

    _hoja(wb, 'Detalle', ['Fecha', 'Sucursal', 'Factura', 'Orden', 'Cliente', 'Equipo', 'Tipo', 'Clase',
                          'Código', 'Descripción', 'Línea', 'Técnico', 'Cantidad', 'Bruto Bs', 'Descuento Bs',
                          'Neto Bs', 'IVA Bs', 'Ingreso sin IVA Bs', 'Costo Bs', 'Margen Bs'],
          [[f['fecha'], datos['sucursales'].get(f['sucursal'], f['sucursal']), f['documento'], f['orden'] or '', f['cliente'], f['objeto'],
            'Mano de obra' if f['es_servicio'] else 'Repuesto', f['clase'], f['codigo'], f['descripcion'],
            f['linea'], f['tecnico'], f['cantidad'], f['bruto'], f['descuento'], f['neto'], f['iva'],
            f['ingreso'], f['costo'], f['margen']] for f in datos['detalle']],
          moneda=(14, 15, 16, 17, 18, 19, 20), anchos={1: 12, 5: 34, 6: 24, 10: 40, 12: 26})
    for fila in wb['Detalle'].iter_rows(min_row=2):
        fila[0].number_format = 'yyyy-mm-dd'

    parametros = [
        ['Período', f"{datos['desde']} al {datos['hasta']} (ambos incluidos)"],
        ['Sucursales', ', '.join(f'{k} {v}' for k, v in datos['sucursales'].items())],
        ['Línea', datos['linea'] or 'Todas'],
        ['Empresa', '98101'],
        ['Fuente', 'Facturas de servicio del taller (vsevtase/vsdvtase) en estado VIGENTE. '
                   'Las facturas anuladas y no vigentes quedan fuera.'],
        ['Moneda', 'Bolivianos. El taller factura en Bs y el costo del repuesto se guarda en Bs en la '
                   'propia factura: no interviene ningún tipo de cambio.'],
        ['Ingreso', 'Venta neta del renglón (ya con el descuento aplicado) menos su IVA.'],
        ['Margen mano de obra', 'Igual al ingreso: los servicios no tienen costo registrado.'],
        ['Margen repuestos', 'Ingreso menos el costo del renglón de la factura (vsdfctmn), que es el costo '
                             'del almacén del taller al momento de la venta.'],
        ['Impuesto a las transacciones', 'No se resta, igual que en el comparativo de gestiones.'],
        ['Mano de obra / repuestos', 'Según la clase del renglón (vsclaser): REPUESTOS es inventario, '
                                     'el resto son servicios.'],
        ['Técnico', 'Quien ejecutó el servicio, del renglón de servicio realizado. Los repuestos no '
                    'tienen técnico. Las ventas sin orden de trabajo pueden no tenerlo.'],
        ['Sin orden de trabajo', 'Se incluyen: el taller también factura sin abrir orden.'],
        ['Lectura', 'Solo SELECT. No se garantiza una instantánea única frente a cambios concurrentes.'],
        ['Generado', str(datos['generado'])],
    ]
    _hoja(wb, 'Parámetros', ['Parámetro', 'Valor'], parametros, anchos={1: 30, 2: 110})
    for fila in wb['Parámetros'].iter_rows(min_row=2):
        from openpyxl.styles import Alignment
        fila[1].alignment = Alignment(wrap_text=True, vertical='center')
        wb['Parámetros'].row_dimensions[fila[0].row].height = 30

    if datos['avisos']:
        _hoja(wb, 'Observaciones', ['Observación'], [[a] for a in datos['avisos']], anchos={1: 110})
    atomic_write(ruta, wb.save)
    return ruta


# ---------- comparativo entre dos períodos ----------

def _etiqueta(p):
    return f"{p['desde']} al {p['hasta']}"


def _filas_comparativo(grupos, extra=None):
    return [[*( [g[extra]] if extra else [] ), g['nombre'],
             g['anterior']['ingreso'], g['actual']['ingreso'], g['variacion_ingreso'],
             g['anterior']['margen'], g['actual']['margen'], g['variacion_margen'],
             g['actual']['margen_pct']] for g in grupos]


def exportar_comparativo(datos, ruta):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    wb = Workbook()
    wb.remove(wb.active)
    anterior, actual = datos['periodos']
    etiquetas = [_etiqueta(anterior), _etiqueta(actual)]

    filas = []
    for titulo, bloque in (('Total', 'total'), ('Mano de obra', 'servicios'), ('Repuestos', 'repuestos')):
        r = datos['resumen'][bloque]
        filas.append([f'{titulo} · ingreso sin IVA Bs', r['anterior']['ingreso'], r['actual']['ingreso'],
                      r['variacion_ingreso']])
        filas.append([f'{titulo} · margen Bs', r['anterior']['margen'], r['actual']['margen'],
                      r['variacion_margen']])
    filas.append(['% margen sobre ingreso', datos['resumen']['total']['anterior']['margen_pct'],
                  datos['resumen']['total']['actual']['margen_pct'], None])
    for campo, titulo in (('facturas', 'Facturas'), ('ordenes', 'Órdenes de trabajo'),
                          ('clientes', 'Clientes atendidos')):
        filas.append([titulo, anterior[campo], actual[campo], None])
    hoja = _hoja(wb, 'Comparativo', ['Indicador', etiquetas[0], etiquetas[1], 'Variación'], filas,
                 moneda=(2, 3), porcentaje=(4,), anchos={1: 34, 2: 24, 3: 24})
    for fila in (8, 10, 11, 12):   # % de margen y conteos: no son importes
        hoja.cell(fila, 2).number_format = PORCENTAJE if fila == 8 else '0'
        hoja.cell(fila, 3).number_format = PORCENTAJE if fila == 8 else '0'

    encabezado = [f'Ingreso {etiquetas[0]}', f'Ingreso {etiquetas[1]}', 'Variación ingreso',
                  f'Margen {etiquetas[0]}', f'Margen {etiquetas[1]}', 'Variación margen', '% margen actual']
    _hoja(wb, 'Por línea', ['Código', 'Línea'] + encabezado, _filas_comparativo(datos['lineas'], 'linea_id'),
          moneda=(3, 4, 6, 7), porcentaje=(5, 8, 9), anchos={1: 12, 2: 34})
    _hoja(wb, 'Por clase de trabajo', ['Clase'] + encabezado, _filas_comparativo(datos['clases']),
          moneda=(2, 3, 5, 6), porcentaje=(4, 7, 8), anchos={1: 34})
    _hoja(wb, 'Por técnico', ['Técnico'] + encabezado, _filas_comparativo(datos['tecnicos']),
          moneda=(2, 3, 5, 6), porcentaje=(4, 7, 8), anchos={1: 34})

    parametros = [
        ['Período anterior', etiquetas[0]],
        ['Período actual', etiquetas[1]],
        ['Sucursales', ', '.join(f'{k} {v}' for k, v in datos['sucursales'].items())],
        ['Variación', 'Del período actual frente al anterior. Sin base anterior o con base cero: '
                      '+100 %, misma convención que el comparativo de gestiones.'],
        ['Líneas', 'Solo repuestos: la mano de obra no tiene línea de producto. Se comparan todas '
                   'las líneas de ambos períodos, aunque en uno de ellos no haya facturación.'],
        ['Clases de trabajo', 'Incluye la mano de obra (mantenimiento, reparación, tornería…) y '
                              'REPUESTOS como una clase más.'],
        ['Moneda', 'Bolivianos. No interviene ningún tipo de cambio.'],
        ['Ingreso y margen', 'Igual que en el reporte de taller: ingreso = neto − IVA; la mano de '
                             'obra no tiene costo.'],
        ['Generado', str(datos['generado'])],
    ]
    _hoja(wb, 'Parámetros', ['Parámetro', 'Valor'], parametros, anchos={1: 26, 2: 110})
    for fila in wb['Parámetros'].iter_rows(min_row=2):
        fila[1].alignment = Alignment(wrap_text=True, vertical='center')
        wb['Parámetros'].row_dimensions[fila[0].row].height = 30
    if datos['avisos']:
        _hoja(wb, 'Observaciones', ['Observación'], [[a] for a in datos['avisos']], anchos={1: 110})
    atomic_write(ruta, wb.save)
    return ruta
