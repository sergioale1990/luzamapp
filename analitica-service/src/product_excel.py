"""Excel del análisis histórico de producto (antes vivía dentro de la ventana Tk)."""
from decimal import Decimal


def export_product_analysis(data, start_date, end_date, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    summary = wb.active
    summary.title = 'Resumen'
    for row in [
        ['ANÁLISIS HISTÓRICO DE PRODUCTO', ''], ['Empresa', '98101'],
        ['Código interno', data['codigo']], ['Código fábrica', data.get('fabrica') or ''],
        ['Descripción', data.get('descripcion') or ''],
        ['Fecha desde', start_date], ['Fecha hasta', end_date],
        ['Stock inicial', float(data['stock_inicial'])],
        ['Movimiento neto período', float(data['movimiento_periodo'])],
        ['Stock final', float(data['stock_final'])], ['Stock actual', float(data['stock_actual'])],
        ['Unidades vendidas', float(data['unidades_vendidas'])],
        ['Total vendido Bs', float(data['importe_vendido'])],
    ]:
        summary.append(row)
    for c in summary[1]:
        c.font = Font(bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='17365D')
    summary.column_dimensions['A'].width = 30
    summary.column_dimensions['B'].width = 65
    sh = wb.create_sheet('Ventas detalladas')
    sh.append(['Código interno', 'Código fábrica', 'Descripción', 'Fecha', 'Sucursal', 'Nº venta',
               'Cantidad', 'Precio unitario Bs', 'Importe Bs'])
    for r in data['ventas']:
        vals = [r.get(k) for k in ('codigo', 'fabrica', 'descripcion', 'fecha', 'sucursal', 'venta',
                                   'cantidad', 'precio', 'importe')]
        sh.append([float(v) if isinstance(v, Decimal) else v for v in vals])
    for c in sh[1]:
        c.font = Font(bold=True, color='FFFFFF')
        c.fill = PatternFill('solid', fgColor='17365D')
    sh.freeze_panes = 'A2'
    sh.auto_filter.ref = sh.dimensions
    for i, w in enumerate([16, 20, 48, 20, 14, 14, 12, 20, 18], 1):
        sh.column_dimensions[get_column_letter(i)].width = w
    wb.save(path)
