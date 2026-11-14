"""Read-only extraction and auditable daily inventory for the thesis dataset."""
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
import os
import re
import tempfile

COMPANY = '98101'
ZERO = Decimal('0')
VERSION = '1.0.0'

PRODUCT_SQL = '''SELECT ivprnpro AS product_id, ivprcfab AS factory_code,
    ivprdesc AS description, ivprline AS line_id
    FROM ivproduc WHERE ivprofic = ? AND ivprnpro = ?'''

# No window frames, TRY_CONVERT, STRING_SPLIT or other post-2008 features.
# The scalar subqueries avoid multiplying ledger rows when headers are ambiguous.
MOVEMENTS_SQL = '''SELECT k.ivkpncor AS movement_id, k.ivkpofic AS company_id,
    k.ivkpnpro AS product_id, k.ivkpalma AS warehouse_id,
    k.ivkpndoc AS document_id, k.ivkptdoc AS document_type,
    k.ivkpftra AS movement_date, k.ivkpcmov AS direction,
    k.ivkpctra AS concept, k.ivkpcant AS quantity,
    k.ivkpctus AS cost_usd_original, k.ivkpctmn AS cost_bs_original,
    CASE WHEN k.ivkpctra = '05605' THEN
      (SELECT COUNT(*) FROM vtvtapro v WHERE v.vtvpofic = k.ivkpofic
       AND v.vtvptdoc = k.ivkptdoc AND v.vtvpndoc = k.ivkpndoc)
      ELSE 0 END AS header_count,
    CASE WHEN k.ivkpctra = '05605' THEN
      (SELECT MAX(v.vtvpesta) FROM vtvtapro v WHERE v.vtvpofic = k.ivkpofic
       AND v.vtvptdoc = k.ivkptdoc AND v.vtvpndoc = k.ivkpndoc)
      ELSE NULL END AS sale_status
    FROM ivkardex k
    WHERE k.ivkpofic = ? AND k.ivkpnpro = ? AND k.ivkpftra < ?
    ORDER BY k.ivkpftra, k.ivkpncor, k.ivkpalma, k.ivkptdoc, k.ivkpndoc'''


def parse_codes(text):
    tokens = [t for t in re.split(r'[\s,;]+', text.strip()) if t]
    if not tokens:
        raise ValueError('Introduce al menos un código interno.')
    if any(not re.fullmatch(r'[0-9]{1,10}', t) for t in tokens):
        raise ValueError('Usa códigos internos enteros separados por espacios, comas o saltos de línea.')
    codes = list(dict.fromkeys(str(int(t)) for t in tokens))
    if any(int(c) <= 0 or int(c) > 2147483647 for c in codes):
        raise ValueError('Los códigos deben ser enteros positivos válidos.')
    if len(codes) > 1000:
        raise ValueError('Exporta como máximo 1000 productos por archivo.')
    return codes


def validate_dates(start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last or first < date(1753, 1, 1) or last >= date.max:
        raise ValueError('Rango de fechas inválido para SQL Server.')
    if last >= date.today():
        raise ValueError('Selecciona una fecha final anterior a hoy para exportar días completos.')
    return first, last


def code(value):
    return str(value).strip().zfill(5) if value is not None else ''


def number(value):
    if value is None:
        raise ValueError('Hay cantidades nulas en el kardex. Revísalas antes de exportar.')
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError('Cantidad no finita en el kardex.')
    return result


def category(direction, concept):
    if direction == '05701':
        return {'05501': 'inventario_inicial', '05502': 'compra',
                '05503': 'devolucion', '05504': 'ajuste_positivo',
                '05520': 'traspaso_entrada'}.get(concept, 'otros_ingresos')
    if direction == '05702':
        return {'05605': 'venta', '05620': 'traspaso_salida',
                '05601': 'diferencia_conteo'}.get(concept, 'otros_egresos')
    return 'direccion_desconocida'


def as_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(str(value)).date()


def prepare_product(product, movements, first, last):
    """Do not repair, drop or silently change signed ledger quantities."""
    pid = str(product['product_id']).strip()
    issues, detail = [], []
    buckets = defaultdict(lambda: defaultdict(lambda: ZERO))
    opening, net = ZERO, ZERO
    first_seen = None
    seen_ids = set()
    stock_uncertain = False
    issue_days = set()
    for row in movements:
        day = as_date(row['movement_date'])
        if day > last:
            continue
        first_seen = min(first_seen, day) if first_seen else day
        qty = number(row['quantity'])
        direction, concept = code(row['direction']), code(row['concept'])
        kind = category(direction, concept)
        warnings = []
        if direction not in ('05701', '05702') or (direction == '05701' and qty < 0) or (direction == '05702' and qty > 0):
            warnings.append('SIGNO_DIRECCION: posible reversión; no se cambió la cantidad')
        key = (str(row['company_id']), str(row['movement_id']))
        if key in seen_ids:
            warnings.append('IDENTIFICADOR_REPETIDO: verificar clave; no se eliminó el registro')
        seen_ids.add(key)
        verified = (int(row.get('header_count') or 0) == 1 and code(row.get('sale_status')) == '91001')
        sale_ok = kind == 'venta' and qty < 0 and verified
        if concept == '05605' and not sale_ok:
            warnings.append('VENTA_POR_REVISAR: estado, cabecera o signo; excluida de ventas válidas, conservada en stock')
        if warnings:
            stock_uncertain = True
            issue_days.add(day)
            for warning in warnings:
                issues.append([pid, day, row['movement_id'], warning])
        if day < first:
            opening += qty
            continue
        net += qty
        values = buckets[day]
        values['movement_net'] += qty
        values['movement_count'] += 1
        values['inbound'] += max(qty, ZERO)
        values['outbound'] += max(-qty, ZERO)
        if sale_ok:
            values['sales_valid'] += -qty
        elif concept == '05605':
            values['sales_review_signed'] += -qty
            values['sales_review_count'] += 1
        if kind == 'devolucion':
            values['returns_signed'] += qty
        if kind == 'compra':
            values['purchases_signed'] += qty
        if kind in ('traspaso_entrada', 'traspaso_salida'):
            values['transfer_net'] += qty
        if kind in ('otros_egresos', 'diferencia_conteo'):
            values['other_outbound_signed'] += -qty
        detail.append([pid, row['company_id'], row['warehouse_id'], row['movement_id'],
                       row['document_type'], row['document_id'], row['movement_date'],
                       direction, concept, kind, qty, row.get('cost_usd_original'),
                       row.get('cost_bs_original'), row.get('header_count'),
                       row.get('sale_status'), sale_ok, '; '.join(warnings)])
    if first_seen is None:
        issues.append([pid, None, None, 'SIN_HISTORIAL: no se generaron ceros de ventas'])
        stock_uncertain = True
    elif first_seen >= first:
        issues.append([pid, first_seen, None, 'HISTORIAL_INICIA_EN_PERIODO: confirmar alta y completitud; saldo previo supuesto cero'])
        stock_uncertain = True
    issues.append([pid, None, None, 'ALCANCE: stock registrado desde el historial disponible; no equivale a stock libre de reservas'])
    if stock_uncertain:
        issues.append([pid, None, None, 'REVISAR_HISTORIAL: las inconsistencias pueden afectar saldos posteriores'])
    daily = []
    balance = opening
    if first_seen:
        day = max(first, first_seen)
        while day <= last:
            v = buckets[day]
            begin = balance
            balance += v['movement_net']
            negative = begin < 0 or balance < 0
            if negative:
                issues.append([pid, day, None, 'SALDO_NEGATIVO: se conserva; no implica ventas perdidas'])
            daily.append([pid, day, product.get('line_id'), v['sales_valid'],
                          v['sales_review_signed'], v['sales_review_count'],
                          v['returns_signed'], v['purchases_signed'], v['other_outbound_signed'],
                          v['transfer_net'], begin, v['inbound'], v['outbound'],
                          v['movement_net'], balance, max(balance, ZERO),
                          negative, stock_uncertain or negative, day in issue_days,
                          int(v['movement_count'])])
            day += timedelta(days=1)
    summary = [pid, product.get('factory_code'), product.get('description'),
               product.get('line_id'), first_seen, opening if first_seen else None, net if first_seen else None, opening + net if first_seen else None,
               sum((r[3] for r in daily), ZERO), len(detail), stock_uncertain]
    return summary, detail, daily, issues


class ExcelWriter:
    """Stream rows and split sheets before the Excel row limit."""
    def __init__(self):
        from openpyxl import Workbook
        self.workbook = Workbook(write_only=True)
        self.sheets = {}
        self.counts = defaultdict(int)

    def add(self, name, headers, values=None):
        from openpyxl.cell import WriteOnlyCell
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter
        if name not in self.sheets or self.sheets[name][1] >= 1048576:
            self.counts[name] += 1
            suffix = '' if self.counts[name] == 1 else '_' + str(self.counts[name])
            sheet = self.workbook.create_sheet(name[:31-len(suffix)] + suffix)
            sheet.freeze_panes = 'A2'
            for index, label in enumerate(headers, 1):
                sheet.column_dimensions[get_column_letter(index)].width = min(48, max(18, len(label)+2))
            cells = []
            for label in headers:
                cell = WriteOnlyCell(sheet, label)
                cell.font = Font(bold=True, color='FFFFFF')
                cell.fill = PatternFill('solid', fgColor='17365D')
                cells.append(cell)
            sheet.append(cells)
            self.sheets[name] = [sheet, 1, len(headers)]
        if values is not None:
            sheet, count, columns = self.sheets[name]
            cells = []
            for value in values:
                cell = WriteOnlyCell(sheet, float(value) if isinstance(value, Decimal) else value)
                if isinstance(value, str):
                    cell.data_type = 's'  # Export database text literally, never as an Excel formula.
                elif isinstance(value, datetime):
                    cell.number_format = 'yyyy-mm-dd hh:mm:ss'
                elif isinstance(value, date):
                    cell.number_format = 'yyyy-mm-dd'
                elif isinstance(value, Decimal):
                    cell.number_format = '#,##0.####'
                cells.append(cell)
            sheet.append(cells)
            self.sheets[name][1] += 1

    def save(self, path):
        from openpyxl.utils import get_column_letter
        for sheet, count, columns in self.sheets.values():
            sheet.auto_filter.ref = f'A1:{get_column_letter(columns)}{count}'
        self.workbook.save(path)


PRODUCT_HEADERS = ['product_id', 'factory_code', 'description', 'line_id', 'first_movement_date', 'opening_stock', 'period_net', 'closing_stock', 'sales_valid', 'period_rows', 'history_review_required']
MOVEMENT_HEADERS = ['product_id', 'company_id', 'warehouse_id', 'movement_id', 'document_type', 'document_id', 'movement_date', 'direction', 'concept', 'category', 'quantity_signed', 'cost_usd_original', 'cost_bs_original', 'header_count', 'sale_status', 'included_in_sales', 'review_notes']
DAILY_HEADERS = ['product_id', 'date', 'line_id', 'sales_valid', 'sales_review_signed', 'sales_review_count', 'returns_signed', 'purchases_signed', 'other_outbound_signed', 'transfer_net', 'opening_stock', 'inbound', 'outbound', 'movement_net', 'closing_stock', 'stock_nonnegative_display', 'negative_stock', 'stock_review_required', 'movement_review_today', 'movement_count']
SALES_HEADERS = DAILY_HEADERS[:7] + ['sales_review_required']
ISSUE_HEADERS = ['product_id', 'date', 'movement_id', 'observation']


def fetch_dicts(cursor):
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def export_dataset(codes_text, start, end, output_path, progress=None, connection_factory=None):
    codes = parse_codes(codes_text)
    first, last = validate_dates(start, end)
    if connection_factory is None:
        from db import get_connection
        connection_factory = get_connection
    if Path(output_path).suffix.lower() != '.xlsx':
        raise ValueError('El archivo de salida debe tener extensión .xlsx.')
    writer = ExcelWriter()
    for name, headers in [('Productos', PRODUCT_HEADERS), ('Movimientos', MOVEMENT_HEADERS),
                          ('Stock_diario', DAILY_HEADERS), ('Ventas_diarias', SALES_HEADERS),
                          ('Observaciones', ISSUE_HEADERS), ('Parametros', ['parameter', 'value'])]:
        writer.add(name, headers)
    started = datetime.now()
    params = [
        ('extractor_version', VERSION), ('company_id', COMPANY), ('start_date', first),
        ('end_date_inclusive', last), ('started_at_local', started),
        ('warehouses', 'Todos los almacenes presentes en ivkardex para la empresa'),
        ('opening_rule', 'SUM(ivkpcant) anterior a fecha inicial; 05501 es apertura única según usuario'),
        ('sales_rule', '05605 + 05702 + cantidad negativa + una cabecera vtvtapro con estado 91001'),
        ('sale_header_link', 'empresa + ivkptdoc/vtvptdoc + ivkpndoc/vtvpndoc; conciliar en base real'),
        ('stock_rule', 'SUM firmado de todo el kardex disponible; no se borran ni se corrigen movimientos'),
        ('returns', '05503 separado; no se resta automáticamente de ventas ni se vincula a venta original'),
        ('transfer_in_code', '05520 observado en captura; verificar catálogo real'),
        ('missing_days', 'Cero después del primer movimiento, bajo supuesto de extracción completa; no equivale a demanda cero'),
        ('status_limit', 'Solo se cotejan cabeceras de ventas; validez de los demás conceptos pendiente de confirmar'),
        ('availability_limit', 'Saldo registrado, no stock disponible descontando reservas; no estima ventas perdidas'),
        ('concurrency', 'SELECT bajo aislamiento por defecto; extraer sin movimientos concurrentes para conciliar'),
        ('cost_limit', 'Costos originales sin interpretar como precio o costo unitario'),
        ('lead_times', 'No aplicados: este módulo solo extrae datos, no pronostica'),
    ]
    for item in params:
        writer.add('Parametros', ['parameter', 'value'], item)
    conn = None
    found = rows_count = observations = 0
    temp_path = None
    try:
        conn = connection_factory()
        cursor = conn.cursor()
        conn.timeout = 180
        for index, pid in enumerate(codes, 1):
            if progress:
                progress(f'Producto {index}/{len(codes)} · {pid}: leyendo historial...')
            writer.add('Parametros', ['parameter', 'value'], ('requested_product_id', pid))
            cursor.execute(PRODUCT_SQL, COMPANY, pid)
            products = fetch_dicts(cursor)
            if len(products) != 1:
                writer.add('Observaciones', ISSUE_HEADERS, [pid, None, None, 'PRODUCTO_NO_ENCONTRADO_O_DUPLICADO_EN_MAESTRO'])
                observations += 1
                continue
            cursor.execute(MOVEMENTS_SQL, COMPANY, pid, last + timedelta(days=1))
            movements = fetch_dicts(cursor)
            summary, detail, daily, issues = prepare_product(products[0], movements, first, last)
            found += 1
            rows_count += len(detail)
            observations += len(issues)
            writer.add('Productos', PRODUCT_HEADERS, summary)
            for row in detail:
                writer.add('Movimientos', MOVEMENT_HEADERS, row)
            for row in daily:
                writer.add('Stock_diario', DAILY_HEADERS, row)
                writer.add('Ventas_diarias', SALES_HEADERS, row[:7] + [bool(row[5])])
            for row in issues:
                writer.add('Observaciones', ISSUE_HEADERS, row)
        writer.add('Parametros', ['parameter', 'value'], ('finished_at_local', datetime.now()))
        if progress:
            progress('Guardando Excel...')
        fd, temp_path = tempfile.mkstemp(suffix='.xlsx', dir=Path(output_path).resolve().parent)
        os.close(fd)
        writer.save(temp_path)
        os.replace(temp_path, output_path)
        temp_path = None
    except Exception:
        # Close write-only streams without exposing an incomplete final output.
        for sheet in writer.workbook.worksheets:
            if not sheet.closed:
                sheet.close()
        raise
    finally:
        if conn is not None:
            conn.close()
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)
    return (f'Dataset guardado en:\n{output_path}\n\nProductos encontrados: {found}/{len(codes)}'
            f'\nMovimientos del período: {rows_count}\nObservaciones: {observations}'
            '\nRevisa Observaciones y concilia el primer producto con el kardex antes de entrenar.')
