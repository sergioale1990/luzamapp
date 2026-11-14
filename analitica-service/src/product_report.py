"""Análisis histórico de producto para empresa 98101."""
from datetime import date, timedelta
from decimal import Decimal
from db import get_connection

COMPANY = "98101"


def _dates(start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last:
        raise ValueError("La fecha inicial es posterior a la final.")
    if last == date.max:
        raise ValueError("La fecha final debe ser anterior al 9999-12-31.")
    return first, last


def product_info(code):
    sql = """
        SELECT TOP 1 ivprnpro AS codigo, ivprcfab AS fabrica, ivprdesc AS descripcion
        FROM ivproduc
        WHERE ivprofic = ? AND ivprnpro = ?
    """
    with get_connection() as conn:
        cur = conn.cursor(); cur.execute(sql, COMPANY, code.strip())
        row = cur.fetchone()
        if not row:
            raise ValueError(f"No se encontró el producto {code} en la empresa {COMPANY}.")
        return {"codigo": row.codigo, "fabrica": row.fabrica, "descripcion": row.descripcion}


def search_products(text, limit=50):
    term = f"%{text.strip()}%"
    sql = f"""
        SELECT TOP {int(limit)} ivprnpro AS codigo, ivprcfab AS fabrica, ivprdesc AS descripcion
        FROM ivproduc
        WHERE ivprofic = ?
          AND (CAST(ivprnpro AS VARCHAR(50)) LIKE ? OR ivprcfab LIKE ? OR ivprdesc LIKE ?)
        ORDER BY ivprdesc
    """
    with get_connection() as conn:
        cur = conn.cursor(); cur.execute(sql, COMPANY, term, term, term)
        return [dict(zip([c[0] for c in cur.description], r)) for r in cur.fetchall()]


def product_sales(code, start, end):
    first, last = _dates(start, end)
    sql = """
        SELECT p.ivprnpro AS codigo, p.ivprcfab AS fabrica, p.ivprdesc AS descripcion,
               v.vtvpfdoc AS fecha, v.vtvptdoc AS sucursal, v.vtvpndoc AS venta,
               d.vtdpcant AS cantidad, d.vtdppumn AS precio,
               d.vtdpcant * d.vtdppumn AS importe
        FROM vtdetvta d
        INNER JOIN vtvtapro v
          ON v.vtvpofic = d.vtdpofic
         AND v.vtvptdoc = d.vtdptdoc
         AND v.vtvpndoc = d.vtdpndoc
        INNER JOIN ivproduc p
          ON p.ivprofic = d.vtdpofic
         AND p.ivprnpro = d.vtdpnpro
        WHERE d.vtdpofic = ?
          AND d.vtdpnpro = ?
          AND v.vtvpesta = '91001'
          AND v.vtvpfdoc >= ?
          AND v.vtvpfdoc < ?
        ORDER BY v.vtvpfdoc, v.vtvptdoc, v.vtvpndoc
    """
    with get_connection() as conn:
        cur = conn.cursor(); cur.execute(sql, COMPANY, code.strip(), first, last + timedelta(days=1))
        return [dict(zip([c[0] for c in cur.description], r)) for r in cur.fetchall()]


def product_stock(code, start, end):
    first, last = _dates(start, end)
    sql = """
        SELECT
          COALESCE(SUM(CASE WHEN ivkpftra < ? THEN ivkpcant ELSE 0 END), 0) AS stock_inicial,
          COALESCE(SUM(CASE WHEN ivkpftra >= ? AND ivkpftra < ? THEN ivkpcant ELSE 0 END), 0) AS movimiento_periodo,
          COALESCE(SUM(CASE WHEN ivkpftra < ? THEN ivkpcant ELSE 0 END), 0) AS stock_final
        FROM ivkardex
        WHERE ivkpofic = ? AND ivkpnpro = ?
    """
    end_exclusive = last + timedelta(days=1)
    current_sql = """
        SELECT COALESCE(SUM(ivapstto), 0) AS stock_actual
        FROM ivalmpro WHERE ivapofic = ? AND ivapnpro = ?
    """
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, first, first, end_exclusive, end_exclusive, COMPANY, code.strip())
        r = cur.fetchone()
        cur.execute(current_sql, COMPANY, code.strip())
        current = cur.fetchone()[0] or 0
    return {
        "stock_inicial": r.stock_inicial or 0,
        "movimiento_periodo": r.movimiento_periodo or 0,
        "stock_final": r.stock_final or 0,
        "stock_actual": current,
    }


def product_analysis(code, start, end):
    info = product_info(code)
    sales = product_sales(code, start, end)
    stock = product_stock(code, start, end)
    units = sum((Decimal(str(r.get("cantidad") or 0)) for r in sales), Decimal("0"))
    amount = sum((Decimal(str(r.get("importe") or 0)) for r in sales), Decimal("0"))
    return {**info, **stock, "ventas": sales, "unidades_vendidas": units, "importe_vendido": amount}
