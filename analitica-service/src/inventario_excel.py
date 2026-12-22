"""Excel del tablero de inventario. Mismo estilo que los demás reportes."""
from decimal import Decimal

from taller_excel import _hoja, _valor
from sales_comparison import atomic_write

DIAS = '#,##0'


def _dias(valor):
    """Días de inventario. Por encima de cinco años el número exacto no aporta
    nada y sí confunde, así que se informa el umbral."""
    if valor is None:
        return 'Sin ventas en el período'
    if valor > Decimal(1825):
        return 'Más de 5 años'
    return float(valor)


def exportar(datos, ruta):
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    t, p = datos['total'], datos['parametros']

    _hoja(wb, 'Resumen', ['Indicador', 'Valor'], [
        ['Inventario al costo, total Bs', t['costo']],
        ['  en almacenes que venden Bs', t['costo_en_venta']],
        ['  en exhibición (showroom) Bs', t['costo_en_exhibicion']],
        ['Productos con existencia', t['productos']],
        ['Líneas con existencia', t['lineas']],
        ['Período de ventas', f"{datos['periodo']['desde']} al {datos['periodo']['hasta']}"],
        ['Días del período', datos['periodo']['dias']],
        ['Productos por reponer', len(datos['reposicion'])],
        ['Productos en quiebre (se vendieron y hoy están en cero)', datos['quiebres_total']],
        ['Traslados sugeridos', len(datos['traslados'])],
    ], moneda=(2,), anchos={1: 52, 2: 22})

    v = datos.get('valorizacion')
    if v:
        _hoja(wb, 'Costo de reposición', ['Indicador', 'Valor'], [
            ['Tipo de cambio usado (Bs por USD)', v['tipo_cambio']],
            ['Inventario al costo histórico Bs', v['costo_historico']],
            ['Inventario en USD', v['costo_usd']],
            ['Tipo de cambio implícito del inventario', v['tipo_implicito']],
            ['Costo de reponerlo hoy Bs', v['costo_reposicion']],
            ['Diferencia no contabilizada Bs', v['brecha']],
            ['Diferencia sobre el costo del libro', v['brecha_relativa']],
            ['Inventario sin costo en USD Bs', v['sin_costo_usd']],
            ['Costo de lo vendido en el período, histórico Bs', v['vendido_historico']],
            ['Costo de lo vendido en el período, en USD', v['vendido_usd']],
            ['Tipo de cambio implícito de lo vendido', v['tipo_implicito_vendido']],
            ['Costo de reponer lo vendido Bs', v['vendido_reposicion']],
            ['Resultado por tenencia del período Bs', v['tenencia_realizada']],
        ], moneda=(2,), anchos={1: 50, 2: 22})
        hoja = wb['Costo de reposición']
        hoja.cell(8, 2).number_format = '0.0%'
        _hoja(wb, 'Reposición por línea',
              ['Código', 'Línea', 'Costo histórico Bs', 'Costo en USD', 'Costo de reposición Bs',
               'Diferencia Bs', 'Tipo de cambio implícito'],
              [[l['id'], l['nombre'], l['costo'], l['costo_usd'], l['costo_reposicion'],
                l['brecha'], l['tipo_implicito']]
               for l in sorted(datos['lineas'], key=lambda x: -(x['brecha'] or 0))],
              moneda=(3, 4, 5, 6), anchos={2: 28, 3: 20, 5: 22, 6: 18, 7: 22})

    _hoja(wb, 'Por almacén',
          ['Código', 'Almacén', '¿Vende?', 'Inventario al costo Bs', 'Costo vendido en el período Bs',
           'Productos'],
          [[a['codigo'], a['nombre'], 'Sí' if a['vende'] else 'No (exhibición)',
            a['costo'], a['costo_vendido'], a['productos']] for a in datos['almacenes']],
          moneda=(4, 5), anchos={2: 30, 4: 22, 5: 28})

    _hoja(wb, 'Rotación por línea',
          ['Código', 'Línea', 'Inventario al costo Bs', 'En almacenes que venden Bs',
           'En exhibición Bs', 'Costo vendido Bs', 'Días de inventario', 'Rotaciones al año',
           'Origen', 'Intervalo de reposición (días)', 'Cobertura exigida (días)', 'Productos'],
          [[l['id'], l['nombre'], l['costo'], l['costo_en_venta'], l['costo_en_exhibicion'],
            l['costo_vendido'], _dias(l['dias_inventario']), l['rotaciones_ano'],
            l['origen'], l['intervalo_dias'] if l['intervalo_dias'] is not None else 'No medible',
            l['cobertura_dias'], l['productos']] for l in datos['lineas']],
          moneda=(3, 4, 5, 6), anchos={2: 28, 3: 20, 4: 24, 5: 18, 6: 18, 9: 16, 10: 22, 11: 20})

    _hoja(wb, 'Antigüedad del stock',
          ['Días desde la última venta', 'Inventario al costo Bs', 'Productos'],
          [[a['nombre'], a['costo'], a['productos']] for a in datos['antiguedad']],
          moneda=(2,), anchos={1: 28, 2: 22})

    _hoja(wb, 'Menor movimiento',
          ['Código línea', 'Línea', 'Producto', 'Descripción', 'Código fábrica', 'Unidades en stock',
           'Valor al costo Bs', 'Unidades vendidas en el período', 'Días sin vender', 'Última venta',
           'Descontinuado', 'Almacenes'],
          [[g['linea'], g['linea_nombre'], x['producto'], x['descripcion'], x['codigo_fabrica'],
            x['unidades'], x['costo'], x['unidades_vendidas'],
            x['dias_sin_vender'] if x['dias_sin_vender'] is not None else 'Nunca se vendió',
            x['ultima_venta'] or 'Nunca', 'Sí' if x['descontinuado'] else '',
            ', '.join(x['almacenes'])]
           for g in datos['lentos'] for x in g['productos']],
          moneda=(7,), anchos={2: 24, 4: 44, 6: 16, 7: 18, 8: 22, 9: 16, 10: 14, 12: 22})

    _hoja(wb, 'Reposición',
          ['Código fábrica', 'Producto', 'Descripción', 'Línea', 'Disponible', 'Demanda diaria',
           'Cobertura exigida (días)', '¿Cobertura medida?', 'Punto de reposición',
           'Faltan (unidades)', 'Días de stock', 'Costo de reponer Bs', '¿Quiebre?', 'Descontinuado'],
          [[r['codigo_fabrica'], r['producto'], r['descripcion'], r['linea_nombre'],
            r['disponible'], r['demanda_diaria'],
            r['cobertura_dias'], 'Sí' if r['cobertura_medida'] else 'No (supuesto por origen)',
            r['punto_reposicion'], r['faltan'],
            r['dias_de_stock'] if r['dias_de_stock'] is not None else 'Sin stock',
            r['costo_reposicion'], 'Sí' if r['quiebre'] else '',
            'Sí' if r['descontinuado'] else ''] for r in datos['reposicion']],
          moneda=(12,), anchos={1: 20, 3: 44, 4: 22, 7: 20, 8: 24, 9: 18, 12: 20})

    _hoja(wb, 'Traslados sugeridos',
          ['Código fábrica', 'Producto', 'Descripción', 'Línea', 'Unidades a mover',
           'Valor al costo Bs', 'Desde', 'Hacia'],
          [[s['codigo_fabrica'], s['producto'], s['descripcion'], s['linea_nombre'],
            s['unidades'], s['costo'], ', '.join(s['desde']), ', '.join(s['hacia'])]
           for s in datos['traslados']],
          moneda=(6,), anchos={1: 20, 3: 44, 4: 22, 6: 20, 7: 22, 8: 22})

    _hoja(wb, 'Quiebres',
          ['Código fábrica', 'Producto', 'Descripción', 'Línea',
           'Unidades vendidas en el período', 'Costo vendido Bs', 'Última venta',
           'Almacenes donde se vendió'],
          [[q['codigo_fabrica'], q['producto'], q['descripcion'], q['linea_nombre'],
            q['unidades_vendidas'], q['costo_vendido'], q['ultima_venta'] or 'n.a.',
            ', '.join(q['almacenes'])] for q in datos['quiebres']],
          moneda=(6,), anchos={1: 20, 3: 44, 4: 22, 5: 26, 6: 18, 8: 26})

    parametros = [
        ['Empresa', '98101'],
        ['Almacenes que venden', ', '.join(f"{a['codigo']} {a['nombre']}"
                                           for a in p['almacenes_que_venden'])],
        ['Almacenes de exhibición', ', '.join(f"{a['codigo']} {a['nombre']}"
                                              for a in p['almacenes_de_exhibicion'])
         + '. Cuentan para el capital inmovilizado pero no para rotación: desde ahí no se vende.'],
        ['Almacenes excluidos', ', '.join(f"{a['codigo']} {a['nombre']}"
                                          for a in p['almacenes_excluidos'])],
        ['Valorización', 'Al costo del ERP (ivalmpro), en bolivianos. No es precio de venta.'],
        ['Costo de reposición', 'El costo en bolivianos quedó fijado al tipo de cambio del día en que '
                               'entró la mercadería. El costo de reposición es el costo en dólares del '
                               'ERP (ivalmpro.ivapctus, ivkardex.ivkpctus) por el tipo de cambio '
                               'vigente. La diferencia es resultado por tenencia: ganancia por una sola '
                               'vez que se agota al reponer el stock, no margen comercial. El costo '
                               'histórico no se modifica: se informan los dos.'],
        ['Movimiento', 'Salidas del kardex con transacción 05605 (venta). Incluye la venta del '
                       'taller, que también deja su salida en el kardex.'],
        ['Días de inventario', 'Costo del stock en almacenes que venden ÷ costo de venta diario '
                              'del período. Una línea sin ventas no tiene días que calcular.'],
        ['Días sin vender', 'Desde la última salida por venta en el kardex. No se usa '
                            'ivalmpro.ivapfuve porque trae fechas de relleno.'],
        ['Stock mínimo', 'El del ERP está cargado en 54 filas de 55.701, así que no se usa: el '
                         'punto de reposición se calcula con la demanda real.'],
        ['Punto de reposición', 'Demanda diaria del período × cobertura exigida. La cobertura es '
                                'el intervalo real entre reposiciones de la línea, por el factor '
                                f"de seguridad ({p['factor']})."],
        ['Origen de la línea', 'Por dónde entra su mercadería: documento 04301 (INGRESO) es '
                               'importación y 04601 (INGRESO COMPRA LOCAL) es nacional. Las '
                               'diferencias de conteo tienen transacción propia y quedan fuera.'],
        ['Plazo de reposición', 'No se puede medir: no hay fecha de pedido en el ERP. Lo que se '
                                'mide es el intervalo entre reposiciones, que es lo que determina '
                                'cuánta cobertura hace falta.'],
        ['Cobertura por omisión', ', '.join(f'{k}: {v} días'
                                            for k, v in p['cobertura_por_origen'].items())
         + '. Se usa solo cuando la línea no tiene reposiciones suficientes para medir su intervalo.'],
        ['Historia de ingresos', f"Desde {p['historia_de_ingresos']}, para medir el intervalo."],
        ['Quiebre', 'Producto que se vendió en el período y hoy está en cero. Entra en la '
                    'reposición con disponible cero.'],
        ['Traslado sugerido', 'Excedente sobre la propia cobertura de un almacén frente al '
                              'faltante de otro. Todo el stock del showroom es excedente, porque '
                              'desde ahí hay que traspasar para poder vender.'],
        ['Lectura', 'Solo SELECT en SQL Server. Las cifras son de este instante.'],
        ['Generado', p['generado']],
    ]
    if datos['incidencias']:
        parametros.append(['Incidencias', ' | '.join(datos['incidencias'][:20])])
    _hoja(wb, 'Parámetros', ['Parámetro', 'Valor'], parametros, anchos={1: 26, 2: 110})
    _ajustar_parametros(wb['Parámetros'])
    atomic_write(ruta, wb.save)
    return f'Reporte guardado en: {ruta}'


def _ajustar_parametros(hoja):
    from openpyxl.styles import Alignment
    for fila in hoja.iter_rows(min_row=2):
        fila[1].alignment = Alignment(wrap_text=True, vertical='center')
        hoja.row_dimensions[fila[0].row].height = 40


def exportar_consignacion(datos, ruta):
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    _hoja(wb, 'Resumen', ['Indicador', 'Valor'], [
        ['Almacén', f"{datos['almacen']} — {datos['nombre']}"],
        ['Productos en consignación', len(datos['productos'])],
        ['Valor al costo Bs', datos['total_costo']],
        [f"Valor a precio de lista {datos['lista']} Bs", datos['total_precio']],
        ['Diferencia (margen en poder del distribuidor) Bs', datos['margen']],
        ['Productos sin precio en la lista', len(datos['sin_precio'])],
        ['Tipo de cambio usado (Bs por USD)', datos['tipo_cambio']],
    ], moneda=(2,), anchos={1: 48, 2: 22})
    _hoja(wb, 'Productos',
          ['Código fábrica', 'Producto', 'Descripción', 'Línea', 'Unidades', 'Valor al costo Bs',
           'Valor a precio de lista Bs', 'Diferencia Bs'],
          [[x['codigo_fabrica'], x['producto'], x['descripcion'], x['linea_nombre'], x['unidades'],
            x['costo'], x['precio'], x['margen']] for x in datos['productos']],
          moneda=(6, 7, 8), anchos={1: 20, 3: 46, 4: 22, 6: 18, 7: 24, 8: 18})
    if datos['sin_precio']:
        _hoja(wb, 'Sin precio en la lista',
              ['Código fábrica', 'Producto', 'Descripción', 'Unidades', 'Valor al costo Bs'],
              [[x['codigo_fabrica'], x['producto'], x['descripcion'], x['unidades'], x['costo']]
               for x in datos['sin_precio']], moneda=(5,), anchos={1: 20, 3: 46})
    _hoja(wb, 'Parámetros', ['Parámetro', 'Valor'], [
        ['Empresa', '98101'],
        ['Qué es', 'Mercadería de LUZAM en poder de un distribuidor. El costo es lo que nos '
                   'costó; el precio de lista es lo que debería facturarse.'],
        ['Precio', f"Lista {datos['lista']} de vtdlipre. Los precios en dólares se convierten al "
                   f"tipo de cambio indicado ({datos['tipo_cambio']} Bs por USD)."],
        ['Sin precio', 'Un producto sin precio en la lista se informa aparte; no se le inventa uno.'],
        ['Lectura', 'Solo SELECT en SQL Server.'],
        ['Generado', datos['generado']],
    ], anchos={1: 22, 2: 110})
    _ajustar_parametros(wb['Parámetros'])
    atomic_write(ruta, wb.save)
    return f'Reporte guardado en: {ruta}'
