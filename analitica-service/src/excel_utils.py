from openpyxl import load_workbook, Workbook


def cell_value_as_string(cell):
    value = cell.value
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def read_rows_from_excel(file_path, start_row=2):
    workbook = load_workbook(file_path, data_only=True)
    sheet = workbook.active
    for row in sheet.iter_rows(min_row=start_row):
        yield row


def export_sales_report(rows, output_path="reporte_ventas.xlsx"):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Reporte de Ventas"

    headers = [
        "Cod. Interno", "Cod. Fabrica", "Descripcion",
        "Qty Vend. Tarija", "QTY Vend. Sucre",
        "QTY Vend. LaPaz", "QTY Vend. Taller",
        "QTY Comp. Totales", "StockDepositoTarija",
        "StockShowRoomTarija", "StockSucre", "StockLaPaz",
        "StockTallerAstra", "StockSantaCruz"
    ]
    sheet.append(headers)

    for item in rows:
        sheet.append([
            item.get("codigoInt", ""),
            item.get("codigoFabrica", ""),
            item.get("descripcion", ""),
            item.get("ventasTarija", 0),
            item.get("ventasSucre", 0),
            item.get("ventasLaPaz", 0),
            item.get("ventasTaller", 0),
            item.get("comprasTotales", 0),
            item.get("StockAlmacenTarija", 0),
            item.get("StockShowRoom", 0),
            item.get("StockSucre", 0),
            item.get("StockLaPaz", 0),
            item.get("StockTallerAstra", 0),
            item.get("StockSantaCruz", 0),
        ])

    autosize_columns(sheet)
    workbook.save(output_path)


def export_sales_detail(rows, output_path="reporte_detalle_ventas.xlsx"):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Detalle de Ventas"

    headers = ["Número de Venta", "Código Producto", "Código Vendedor", "Sucursal", "Forma de Pago", "Costo Total", "Venta Total"]
    sheet.append(headers)

    for item in rows:
        sheet.append([
            item.get("numeroVenta", ""),
            item.get("codigoProducto", ""),
            item.get("codigoVendedor", ""),
            item.get("codigoSucursal", ""),
            item.get("formaPago", ""),
            float(item.get("costoTotal", 0) or 0),
            float(item.get("ventaTotal", 0) or 0),
        ])

    autosize_columns(sheet)
    workbook.save(output_path)


def autosize_columns(sheet):
    for column_cells in sheet.columns:
        max_length = 0
        column_letter = column_cells[0].column_letter
        for cell in column_cells:
            value = "" if cell.value is None else str(cell.value)
            max_length = max(max_length, len(value))
        sheet.column_dimensions[column_letter].width = min(max_length + 2, 60)
