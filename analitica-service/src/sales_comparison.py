"""Comparativos de ventas: exclusivamente SELECT; configuración y Excel locales."""
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import tempfile

WAREHOUSES = {'05405': 'Sucre', '05406': 'La Paz', '05494': 'Central Depósito (Tarija)'}
SALE_TYPES = ('09003', '09004', '09007')
RETURN_TYPE = '10101'   # NOTA CREDITO en cobparam; es el unico tipo de devolucion de venta
ZERO = Decimal('0')
from config import DATA_DIR

CONFIG_PATH = DATA_DIR / 'comparativos_config.json'

# Cada detalle recibe como máximo un resultado agregado del kardex. No se
# enlazan cantidades ni se usa el costo actual de ivalmpro.
SALES_SQL = """
SELECT v.vtvptdoc AS document_type, v.vtvpndoc AS document_id,
       v.vtvpcalm AS warehouse, v.vtvpfdoc AS sale_date,
       d.vtdpnpro AS product_id, d.vtdpcant AS quantity,
       d.vtdppumn AS list_unit_price, d.vtdpdpmn AS discount,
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
  AND v.vtvpcalm=? AND v.vtvpfdoc>=? AND v.vtvpfdoc<?
ORDER BY v.vtvpfdoc,v.vtvptdoc,v.vtvpndoc,d.vtdpnpro
"""

# Devoluciones (notas de credito). A diferencia de la venta, la nota trae su
# propio costo en vtdetdev, asi que el margen devuelto es exacto y no se
# consulta el kardex. Se exige que la venta de origen siga vigente y sea de los
# mismos puntos de venta y almacen que cuenta el reporte: asi la devolucion
# resta exactamente de lo que se sumo, y las notas de taller o de puntos de
# venta antiguos quedan fuera. La fecha que manda es la de la nota.
DEVOLUCIONES_SQL = """
SELECT n.vtdvtdoc AS document_type, n.vtdvndoc AS document_id,
       v.vtvpcalm AS warehouse, n.vtdvfdoc AS sale_date,
       n.vtdvtdve AS origin_type, n.vtdvndve AS origin_id,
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
  AND v.vtvpcalm=? AND n.vtdvfdoc>=? AND n.vtdvfdoc<?
ORDER BY n.vtdvfdoc,n.vtdvndoc,x.vtpdnpro
"""


def number(value):
    if value is None:
        raise ValueError('Falta un importe o cantidad requerido; no se sustituye por cero.')
    try:
        result = Decimal(str(value).strip().replace(',', '.'))
    except InvalidOperation:
        raise ValueError(f'Valor numérico inválido: {value}') from None
    if not result.is_finite():
        raise ValueError('Los importes deben ser finitos.')
    return result


def validate_periods(periods):
    if len(periods) not in (2, 3):
        raise ValueError('Selecciona dos o tres gestiones.')
    result = []
    for p in periods:
        year = int(p['year'])
        start, end = date.fromisoformat(p['start']), date.fromisoformat(p['end'])
        rate = number(p['rate'])
        if start > end or start.year != year or end.year != year or year < 1753 or year >= 9999:
            raise ValueError('Cada período debe estar dentro de su gestión y tener fechas válidas.')
        if rate <= 0:
            raise ValueError('El tipo de cambio debe ser mayor que cero (Bs por USD).')
        result.append(dict(year=year, start=start.isoformat(), end=end.isoformat(), rate=rate))
    if len({p['year'] for p in result}) != len(result):
        raise ValueError('No repitas gestiones.')
    return sorted(result, key=lambda p: p['year'])


def growth(current, previous):
    # Convención solicitada: sin base anterior / base cero = +100 %.
    return Decimal('1') if previous == 0 else (current - previous) / previous


def _linea(r):
    """Línea agrupada de un renglón: las líneas 45 y 441 se consolidan en STIHL."""
    original = str(r['line_id']).strip() if r['line_id'] is not None else ''
    key = '45' if original in ('45', '441') else (original or 'SIN_LINEA')
    if key == '45':
        name = 'STIHL'
    elif key == 'SIN_LINEA':
        name = 'Sin catálogo'   # el producto no tiene línea asignada en el ERP
    else:
        name = str(r['line_name']).strip() if r['line_name'] else f'Sin catálogo ({key})'
    return key, name


def _nueva_linea(key, name):
    return dict(id=key, name=name, sales=ZERO, margin=ZERO, sales_without_cost=ZERO, returns=ZERO)


def _restar_devoluciones(lines, rows, details, issues):
    """Resta las notas de crédito de la venta y del margen de su línea.

    La nota de crédito trae su propio costo en `vtdetdev`, así que el margen
    devuelto es exacto y no hace falta el kardex. Resta en el período de la
    nota, no en el de la venta que anula: es el criterio contable, de modo que
    una venta de diciembre devuelta en enero resta en enero. Una nota sin costo
    utilizable resta la venta y no el margen, la misma regla que una venta sin
    costo. Una línea puede quedar en negativo si en el período se devolvió más
    de lo que se vendió, y así debe mostrarse.
    """
    for row in rows:
        r = dict(row)
        label = (f"Devolución {r['document_type']}/{r['document_id']}, producto {r['product_id']}"
                 f" (venta {r['origin_type']}/{r['origin_id']})")
        sale, vat = number(r['net_sale']), number(r['vat'])
        cost = None
        try:
            cost = number(r['cost'])
            if cost < 0:
                cost = None
                raise ValueError('Costo devuelto negativo; revisar la nota de crédito.')
        except (ValueError, InvalidOperation, TypeError) as exc:
            issues.append(f'{label}: {exc}')
        try:
            qty = number(r['quantity'])
        except (ValueError, InvalidOperation, TypeError):
            qty = None
        key, name = _linea(r)
        line = lines.setdefault(key, _nueva_linea(key, name))
        line['sales'] -= sale
        line['returns'] += sale
        if cost is None:
            # Sin costo no se puede saber cuánto margen se devolvió: se resta la
            # venta y el margen queda intacto, con el importe señalado aparte.
            line['sales_without_cost'] += sale
            margin = None
        else:
            margin = sale - vat - cost
            line['margin'] -= margin
        r.update(movement='Devolución', quantity=None if qty is None else -qty,
                 net_sale=-sale, vat=-vat, unit_cost=(cost / qty) if (cost is not None and qty) else None,
                 total_cost=None if cost is None else -cost,
                 margin=None if margin is None else -margin,
                 kardex_quantity=None, kardex_cost=None, list_unit_price=None, discount=None,
                 sale_unit_price=(-sale / qty) if qty else None,
                 grouped_line_id=key, grouped_line_name=name)
        details.append(r)


def summarize(rows, return_rows=()):
    """Agrupa los renglones por línea y calcula ventas y margen netos.

    Un renglón cuyo costo no se puede determinar NO detiene el reporte: su venta
    se cuenta y su margen no, igual que en el tablero de distribuidores y en el
    reporte de taller. El importe queda aparte en `sales_without_cost` y el
    motivo en `issues`, para que se vea qué parte del margen falta. Lo único que
    sí detiene el reporte es un renglón sin importe de venta: sin él no hay nada
    que sumar y no se sustituye por cero.

    `return_rows` son las notas de crédito del mismo período y almacén: se
    restan de la venta y del margen de su línea, de modo que todas las cifras
    que devuelve esta función ya son netas de devoluciones.
    """
    lines, details, issues = {}, [], []
    unit_costs = {}
    for row in rows:
        r = dict(row)
        label = f"Venta {r['document_type']}/{r['document_id']}, producto {r['product_id']}"
        sale, vat = number(r['net_sale']), number(r['vat'])
        try:
            qty = number(r['quantity'])
        except (ValueError, InvalidOperation, TypeError):
            qty = None
        unit = None
        try:
            if int(r['matches'] or 0) < 1:
                raise ValueError('Sin movimientos de costo coincidentes. Revisar el kardex.')
            kqty = number(r['kardex_quantity'])
            if qty is None or qty <= 0 or kqty == 0:
                raise ValueError('Cantidad vendida no positiva o cantidad de kardex cero; requiere revisión.')
            cost_key = (r['document_type'], r['document_id'], r['warehouse'], r['product_id'])
            if cost_key not in unit_costs:
                # SQL suma exclusivamente el kardex del producto/documento/almacén.
                # La división produce un costo unitario ponderado, sin multiplicar
                # los renglones de venta por los movimientos coincidentes.
                unit_costs[cost_key] = number(r['kardex_cost']) / kqty
            if unit_costs[cost_key] < 0:
                raise ValueError('Costo unitario negativo; revisar signos en kardex.')
            unit = unit_costs[cost_key]
        except (ValueError, InvalidOperation, TypeError) as exc:
            issues.append(f'{label}: {exc}')

        key, name = _linea(r)
        line = lines.setdefault(key, _nueva_linea(key, name))
        line['sales'] += sale
        if unit is None:
            line['sales_without_cost'] += sale
            cost = margin = None
        else:
            cost = unit * qty
            margin = sale - vat - cost
            line['margin'] += margin
        r.update(movement='Venta', unit_cost=unit, total_cost=cost, margin=margin,
                 sale_unit_price=(sale / qty) if qty else None,
                 grouped_line_id=key, grouped_line_name=name)
        details.append(r)
    _restar_devoluciones(lines, return_rows, details, issues)
    return dict(lines=lines, details=details, count=len(details), issues=issues,
                sales=sum((v['sales'] for v in lines.values()), ZERO),
                margin=sum((v['margin'] for v in lines.values()), ZERO),
                sales_without_cost=sum((v['sales_without_cost'] for v in lines.values()), ZERO),
                returns=sum((v['returns'] for v in lines.values()), ZERO))


def top_lines(result):
    return sorted(result['lines'].values(), key=lambda l: (-l['margin'], l['id']))[:10]


def _consultar(cur, sql, *parametros):
    cur.execute(sql, *parametros)
    columnas = [c[0] for c in cur.description]
    return [dict(zip(columnas, fila)) for fila in cur.fetchall()]


def fetch_comparison(periods, warehouse, connection_factory=None):
    periods = validate_periods(periods)
    if warehouse not in WAREHOUSES:
        raise ValueError('Almacén no habilitado para este módulo.')
    if connection_factory is None:
        from db import get_connection
        connection_factory = get_connection
    conn = connection_factory()
    try:
        cur = conn.cursor()
        results = []
        for p in periods:
            desde = date.fromisoformat(p['start'])
            hasta = date.fromisoformat(p['end']) + timedelta(days=1)
            rows = _consultar(cur, SALES_SQL, '98101', warehouse, desde, hasta)
            devoluciones = _consultar(cur, DEVOLUCIONES_SQL, '98101', warehouse, desde, hasta)
            results.append({**p, **summarize(rows, devoluciones)})
        return dict(warehouse=warehouse, periods=results)
    finally:
        # No commit: el módulo no emite ninguna instrucción de escritura.
        conn.close()


def load_settings():
    from comparison_store import load_origins, save_origins
    config = {}
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open(encoding='utf-8') as f:
            config = json.load(f)
    if not isinstance(config, dict) or not isinstance(config.get('origins', {}), dict):
        raise ValueError('Configuración local de comparativos inválida.')
    # Importación idempotente del JSON anterior; nunca sobrescribe cambios SQLite.
    if config.get('origins'):
        save_origins(config['origins'], only_missing=True)
        atomic_write(CONFIG_PATH, lambda path: Path(path).write_text(
            json.dumps({k:v for k,v in config.items() if k != 'origins'},ensure_ascii=False,indent=2),
            encoding='utf-8'))
    config['origins'] = load_origins()
    return config


def atomic_write(path, writer):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=path.suffix)
    os.close(fd)
    try:
        writer(tmp)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def save_settings(settings):
    from comparison_store import save_origins
    save_origins(settings.get('origins', {}))
    def write(path):
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({k:v for k,v in settings.items() if k != 'origins'}, f, ensure_ascii=False, indent=2)
    atomic_write(CONFIG_PATH, write)


def export_comparison(data, origins, output_path):
    """Exportación nativa de la app con openpyxl, siguiendo ambos formatos."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    periods = data['periods']
    ranked = [(p, top_lines(p)) for p in periods[-2:]]
    needed = {line['id'] for _, lines in ranked for line in lines}
    if any(origins.get(key) not in ('Nacional', 'Importada') for key in needed):
        raise ValueError('Clasifica como nacional o importada cada línea de los dos top 10.')
    wb = Workbook()
    sh = wb.active
    sh.title = 'Comparativo total'
    from comparison_excel import build_totals, build_rankings
    build_totals(sh, periods, f"Almacén {data['warehouse']} — {WAREHOUSES[data['warehouse']]}")
    lines_sh = build_rankings(wb, ranked, origins,
        f"Almacén {data['warehouse']} — {WAREHOUSES[data['warehouse']]}")

    detail=wb.create_sheet('Detalle de cálculo')
    detail.append(['Gestión','Movimiento','Fecha','Punto de venta','Documento','Almacén','Producto','Línea original','Línea agrupada',
                   'Cantidad venta','Venta con descuento Bs','IVA Bs','Cantidad kardex','Costo kardex Bs','Costo unitario Bs','Costo vendido Bs','Margen Bs',
                   'Precio inicial unitario Bs','Descuento Bs','Precio final unitario Bs'])
    for p in periods:
        for r in p['details']:
            values=[p['year'], r.get('movement','Venta')]+[r[k] for k in ('sale_date','document_type','document_id','warehouse','product_id',
                'line_id','grouped_line_name','quantity','net_sale','vat','kardex_quantity','kardex_cost','unit_cost','total_cost','margin')]
            values.extend([r.get('list_unit_price'), r.get('discount'), r['sale_unit_price']])
            if detail.max_row>=1048576:
                raise ValueError('El detalle supera el límite de Excel; divide el período.')
            detail.append([float(v) if isinstance(v,Decimal) else v for v in values])
    detail.auto_filter.ref=detail.dimensions
    params=wb.create_sheet('Parámetros')
    for row in [
        ['Empresa','98101'],['Almacén',data['warehouse']],['Estado válido','91001'],
        ['Puntos de venta',', '.join(SALE_TYPES)],['Transacción kardex venta','05605'],
        ['Fórmula margen','Venta neta − IVA total − (costo kardex / cantidad kardex × cantidad venta)'],
        ['Venta con descuento','vtdetvta.vtdpvnmn es el total del renglón con descuento ya aplicado; se suma sin restar de nuevo el descuento ni multiplicar por cantidad.'],
        ['Enlace kardex','Empresa + punto de venta/tipo documento + documento + producto + almacén; sin igualdad de cantidades'],
        ['Costo','Histórico del kardex: SUM(costo) / SUM(cantidad) por documento, producto y almacén. Se calcula una vez y aplica a la cantidad de cada renglón vendido.'],
        ['Agrupación','45 + 441 → STIHL, antes del ranking'],
        ['Devoluciones','Las notas de crédito (tipo 10101) se restan de la venta y del margen de su línea, así que '
                        'todas las cifras del reporte son netas. Restan en el período de la nota, no en el de la '
                        'venta que anula. Solo se consideran notas vigentes cuya venta de origen sigue vigente y '
                        'pertenece a los mismos puntos de venta y almacén del reporte. El costo devuelto sale de la '
                        'propia nota (vtdetdev), no del kardex. En la hoja Detalle aparecen como Movimiento = '
                        'Devolución, con importes negativos.'],
        ['Comparación por línea','Misma línea agrupada contra todas las líneas anteriores; ranking por margen'],
        ['Sin ventas','Un período sin registros válidos se presenta con cero'],
        ['Lectura','SELECT únicamente. No se garantiza instantánea única entre consultas; evitar cambios concurrentes.'],
        ['Histórico','Se usa el catálogo actual de productos y líneas y el estado actual de la venta.'],
        ['Porcentajes origen','Muestreo: únicamente margen de los diez primeros de cada gestión.'],
        ['Ventas sin costo','Un renglón sin costo utilizable en el kardex no detiene el reporte: su venta se '
                            'cuenta y su margen no. El importe aparece abajo por gestión y el detalle de cada caso '
                            'en la hoja Observaciones. Mientras existan, el margen está subestimado.'],
    ]: params.append(row)
    for p in periods:
        sin_costo, devuelto = p.get('sales_without_cost', ZERO), p.get('returns', ZERO)
        # La venta neta puede ser cero (o negativa) si se devolvió todo lo vendido.
        parte = f" ({sin_costo / p['sales']:.1%} de la venta)" if p['sales'] else ''
        aviso = f" | SIN COSTO: Bs {sin_costo:,.2f} de {p['sales']:,.2f}{parte}" if sin_costo else ''
        if devuelto:
            aviso += f" | DEVOLUCIONES RESTADAS: Bs {devuelto:,.2f}"
        params.append([str(p['year']),
                       f"{p['start']} a {p['end']} | TC {p['rate']} Bs/USD | {p['count']} renglones{aviso}"])
    incidencias = [(p['year'], i) for p in periods for i in p.get('issues', [])]
    if incidencias:
        hoja = wb.create_sheet('Observaciones')
        hoja.append(['Gestión', 'Incidencia'])
        for anio, texto in incidencias:
            hoja.append([anio, texto])
        hoja.column_dimensions['A'].width = 12
        hoja.column_dimensions['B'].width = 120
        hoja.freeze_panes = 'A2'
    for sheet in wb:
        if sheet in (sh, lines_sh):
            continue
        sheet.freeze_panes='A8' if sheet==lines_sh else ('B6' if sheet==sh else 'A2')
        sheet.sheet_view.showGridLines=False
        for row in sheet:
            for cell in row:
                if cell.data_type=='s' and str(cell.value).startswith(('=','+','-','@')):
                    cell.data_type='s'
                if isinstance(cell.value,(float,int)) and cell.row not in (3,4) and cell.number_format=='General':
                    cell.number_format='#,##0.00'
                if cell.data_type=='f' and cell.number_format=='General': cell.number_format='#,##0.00'
                cell.alignment=Alignment(vertical='center')
        for rownum in ([3,5,8,10] if sheet==sh else [7] if sheet==lines_sh else [1]):
            for cell in sheet[rownum]:
                cell.fill=PatternFill('solid',fgColor='17365D');cell.font=Font(color='FFFFFF',bold=True)
        for i in range(1,sheet.max_column+1): sheet.column_dimensions[get_column_letter(i)].width=23
        sheet.print_options.horizontalCentered=True
        sheet.sheet_properties.pageSetUpPr.fitToPage=True
        sheet.page_setup.orientation='landscape'; sheet.page_setup.paperSize=sheet.PAPERSIZE_A4
        sheet.page_setup.fitToWidth=1; sheet.page_setup.fitToHeight=0
    params.column_dimensions['A'].width=28;params.column_dimensions['B'].width=100
    for row in params:
        row[1].alignment=Alignment(wrap_text=True);params.row_dimensions[row[0].row].height=32
    for row in range(2,detail.max_row+1):
        detail.cell(row,2).number_format='yyyy-mm-dd'
        detail.cell(row,14).number_format='#,##0.000000'
        detail.cell(row,17).number_format='#,##0.000000'
        detail.cell(row,19).number_format='#,##0.000000'
        for col in (1,4,6,7): detail.cell(row,col).number_format='0'
    atomic_write(output_path, wb.save)
    return f'Reporte guardado en: {output_path}'
