from db import get_connection


def get_report_by_line_and_date(codigo_linea, fecha_desde):
    query = """
        SELECT
            p.ivprnpro,
            p.ivprdesc,
            p.ivprcfab,
            SUM(CASE WHEN k.ivkptdoc = '09007' AND k.ivkpcmov = '05702' THEN k.ivkpcant ELSE 0 END) AS ventasTarija,
            SUM(CASE WHEN k.ivkptdoc = '09003' AND k.ivkpcmov = '05702' THEN k.ivkpcant ELSE 0 END) AS ventasSucre,
            SUM(CASE WHEN k.ivkptdoc = '09004' AND k.ivkpcmov = '05702' THEN k.ivkpcant ELSE 0 END) AS ventasLaPaz,
            SUM(CASE WHEN k.ivkptdoc = '18601' AND k.ivkpcmov = '05702' THEN k.ivkpcant ELSE 0 END) AS ventasTaller,
            SUM(CASE WHEN k.ivkptdoc = '04301' OR k.ivkptdoc = '04601' THEN k.ivkpcant ELSE 0 END) AS comprasTotales,
            s1.ivapstdi AS stockDepositoTarija,
            s2.ivapstdi AS stockShowroomTarija,
            s3.ivapstdi AS stockSucre,
            s4.ivapstdi AS stockLaPaz,
            s5.ivapstdi AS stockTallerAstra,
            s6.ivapstdi AS stockSantaCruz
        FROM ivproduc p
        LEFT JOIN ivkardex k ON p.ivprnpro = k.ivkpnpro AND p.ivprofic = k.ivkpofic
        LEFT JOIN ivalmpro s1 ON p.ivprnpro = s1.ivapnpro AND p.ivprofic = s1.ivapofic AND s1.ivapalma = '05494'
        LEFT JOIN ivalmpro s2 ON p.ivprnpro = s2.ivapnpro AND p.ivprofic = s2.ivapofic AND s2.ivapalma = '05495'
        LEFT JOIN ivalmpro s3 ON p.ivprnpro = s3.ivapnpro AND p.ivprofic = s3.ivapofic AND s3.ivapalma = '05405'
        LEFT JOIN ivalmpro s4 ON p.ivprnpro = s4.ivapnpro AND p.ivprofic = s4.ivapofic AND s4.ivapalma = '05406'
        LEFT JOIN ivalmpro s5 ON p.ivprnpro = s5.ivapnpro AND p.ivprofic = s5.ivapofic AND s5.ivapalma = '05408'
        LEFT JOIN ivalmpro s6 ON p.ivprnpro = s6.ivapnpro AND p.ivprofic = s6.ivapofic AND s6.ivapalma = '05414'
        WHERE p.ivprofic = '98101' AND p.ivprline = ?
          AND CONVERT(date, k.ivkpftra) >= ?
        GROUP BY p.ivprnpro, p.ivprdesc, p.ivprcfab, s1.ivapstdi, s2.ivapstdi, s3.ivapstdi, s4.ivapstdi, s5.ivapstdi, s6.ivapstdi
    """
    rows = []
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, codigo_linea, fecha_desde)
        for rs in cursor.fetchall():
            rows.append({
                "codigoInt": rs.ivprnpro,
                "codigoFabrica": rs.ivprcfab,
                "descripcion": rs.ivprdesc,
                "ventasTarija": int(rs.ventasTarija or 0),
                "ventasSucre": int(rs.ventasSucre or 0),
                "ventasLaPaz": int(rs.ventasLaPaz or 0),
                "ventasTaller": int(rs.ventasTaller or 0),
                "comprasTotales": int(rs.comprasTotales or 0),
                "StockAlmacenTarija": int(rs.stockDepositoTarija or 0),
                "StockShowRoom": int(rs.stockShowroomTarija or 0),
                "StockSucre": int(rs.stockSucre or 0),
                "StockLaPaz": int(rs.stockLaPaz or 0),
                "StockTallerAstra": int(rs.stockTallerAstra or 0),
                "StockSantaCruz": int(rs.stockSantaCruz or 0),
            })
    return rows


def get_sales_detail_report(fecha_desde, fecha_hasta):
    query = """
        SELECT
            vta.vtvpndoc AS numeroVenta,
            det.vtdpnpro AS codigoProducto,
            vta.vtvpcven AS codigoVendedor,
            vta.vtvptdoc AS codigoSucursal,
            vta.vtvpfopa AS formaPago,
            det.vtdpctmn AS costoTotal,
            det.vtdpvnmn AS ventaTotal
        FROM vtvtapro vta
        JOIN vtdetvta det
          ON vta.vtvpofic = det.vtdpofic
         AND vta.vtvpndoc = det.vtdpndoc
         AND vta.vtvptdoc = det.vtdptdoc
        WHERE vta.vtvpofic = '98101'
          AND vta.vtvpesta = '91001'
          AND CONVERT(date, vta.vtvpfdoc) BETWEEN ? AND ?
    """
    rows = []
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, fecha_desde, fecha_hasta)
        for rs in cursor.fetchall():
            rows.append({
                "numeroVenta": rs.numeroVenta,
                "codigoProducto": rs.codigoProducto,
                "codigoVendedor": rs.codigoVendedor,
                "codigoSucursal": rs.codigoSucursal,
                "formaPago": rs.formaPago,
                "costoTotal": rs.costoTotal,
                "ventaTotal": rs.ventaTotal,
            })
    return rows
