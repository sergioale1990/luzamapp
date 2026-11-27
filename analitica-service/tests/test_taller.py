"""Reporte de taller, con un ERP simulado. No necesita SQL Server."""
import io
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('ANALITICA_DATA_DIR', tempfile.mkdtemp())
os.environ.setdefault('JWT_SECRET', 'secreto-de-prueba-con-mas-de-32-caracteres')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import jwt
from fastapi.testclient import TestClient
from openpyxl import load_workbook

import config
import db
import main
import taller_report

SUCURSALES = [('18601', 'FACT. (S) TARIJA'), ('18603', 'FACT. (S) SUCRE')]
CARGOS = [('20101', 'JEFE DE TALLER'), ('20102', 'MECANICO')]

COLUMNAS = ['doc_tipo', 'doc_numero', 'fecha', 'cliente_id', 'cliente', 'origen', 'renglon', 'codigo',
            'clase_id', 'cantidad', 'bruto', 'descuento', 'neto', 'iva', 'it', 'costo', 'clase', 'tipo',
            'producto', 'codigo_fabrica', 'linea_id', 'linea', 'servicio', 'tecnico_id', 'tecnico',
            'tecnico_cargo', 'orden', 'orden_recibida', 'orden_concluida', 'objeto']


def renglon(**cambios):
    """Un renglón como lo devuelve DETALLE_SQL. Por defecto, el servicio de la OT 291990."""
    fila = dict(doc_tipo='18601', doc_numero=13461, fecha=datetime(2026, 11, 25), cliente_id=6004,
                cliente='SERGIO LEMA', origen='18701', renglon=58250, codigo=1, clase_id=1,
                cantidad=D(1), bruto=D('219.98'), descuento=D(5), neto=D('214.98'), iva=D('27.95'),
                it=D('6.45'), costo=D(0), clase='MANTENIMIENTO', tipo='18801', producto=None,
                codigo_fabrica=None, linea_id=None, linea=None, servicio='MANTTO MOTOBOMBA',
                tecnico_id=8, tecnico='EDIL AÑAZGO', tecnico_cargo='20102', orden=291990,
                orden_recibida=datetime(2026, 11, 25), orden_concluida=datetime(2026, 11, 25), objeto='MOTOR')
    fila.update(cambios)
    return fila


def repuesto(**cambios):
    base = dict(renglon=58249, codigo=11416, clase_id=5, bruto=D('139.15'), descuento=D(2), neto=D('137.15'),
                iva=D('17.83'), it=D('4.11'), costo=D('25.24'), clase='REPUESTOS', tipo='18802',
                producto='FILTRO DE AIRE DE CARTON P/ GX-390', codigo_fabrica='52839367', linea_id=520,
                linea='HONDA', servicio=None, tecnico_id=None, tecnico=None, tecnico_cargo=None)
    base.update(cambios)
    return renglon(**base)


class ErpFalso:
    def __init__(self, filas):
        self.filas, self.sentencias = filas, []

    def __call__(self, *a, **k):
        return self

    def cursor(self):
        return self

    def execute(self, sql, *p):
        self.sentencias.append((sql, p))
        if 'LIKE ' + "'186%'" in sql:
            self.description = [('codigo',), ('nombre',)]
            self._filas = SUCURSALES
        elif 'LIKE ' + "'201%'" in sql:
            self.description = [('codigo',), ('nombre',)]
            self._filas = CARGOS
        else:
            documentos = {str(x) for x in p[2:-2]}
            desde, hasta = p[-2], p[-1]
            self.description = [(c,) for c in COLUMNAS]
            self._filas = [tuple(f[c] for c in COLUMNAS) for f in self.filas
                           if f['doc_tipo'] in documentos and desde <= f['fecha'].date() < hasta]

    def fetchall(self):
        return self._filas

    def close(self):
        pass


class CalculoTest(unittest.TestCase):
    def test_la_orden_291990_cuadra_con_el_erp(self):
        detalle, avisos = taller_report.preparar([renglon(), repuesto()], dict(CARGOS))
        servicio, parte = detalle[0], detalle[1]
        # Cifras verificadas en orixdbs2 el 2026-11-25.
        self.assertEqual((servicio['ingreso'], servicio['costo'], servicio['margen']),
                         (D('187.03'), D(0), D('187.03')))
        self.assertEqual((parte['ingreso'], parte['costo'], parte['margen']),
                         (D('119.32'), D('25.24'), D('94.08')))
        self.assertEqual(servicio['cargo'], 'MECANICO')
        self.assertEqual(avisos, [])
        r = taller_report.resumir(detalle)
        self.assertEqual(r['total']['neto'], D('352.13'))        # total real de la factura
        self.assertEqual(r['total']['margen'], D('281.11'))
        self.assertEqual(r['servicios']['margen'], D('187.03'))
        self.assertEqual(r['repuestos']['costo'], D('25.24'))
        self.assertEqual((r['facturas'], r['ordenes'], r['facturas_sin_orden'], r['clientes']), (1, 1, 0, 1))
        self.assertAlmostEqual(float(r['total']['margen_pct']), 281.11 / 306.35, places=6)

    def test_agrupaciones(self):
        filas = [renglon(), repuesto(),
                 renglon(doc_numero=13462, clase_id=2, clase='REPARACION', tecnico='PADDY CAMACHO',
                         tecnico_cargo='20101', neto=D(100), iva=D(13), orden=291991),
                 repuesto(doc_numero=13463, doc_tipo='18603', linea_id=58, linea='VULCANO',
                          neto=D(200), iva=D(26), costo=D(50), orden=None, origen='18702')]
        datos = taller_report.resumir(*taller_report.preparar(filas, dict(CARGOS)), dict(SUCURSALES))
        self.assertEqual([(g['nombre'], g['renglones']) for g in datos['por_tecnico']],
                         [('EDIL AÑAZGO', 1), ('PADDY CAMACHO', 1)])
        self.assertEqual([g['nombre'] for g in datos['por_linea']], ['VULCANO', 'HONDA'])
        self.assertEqual([g['nombre'] for g in datos['por_sucursal']], ['FACT. (S) TARIJA', 'FACT. (S) SUCRE'])
        self.assertEqual(sorted(g['nombre'] for g in datos['por_clase']),
                         ['MANTENIMIENTO', 'REPARACION', 'REPUESTOS'])
        self.assertEqual(datos['facturas_sin_orden'], 1)
        self.assertEqual(datos['por_tecnico'][0]['cargo'], 'MECANICO')
        # El técnico solo mira servicios; la línea solo repuestos.
        self.assertEqual(sum(g['renglones'] for g in datos['por_tecnico']), 2)
        self.assertEqual(sum(g['renglones'] for g in datos['por_linea']), 2)

    def test_avisos_y_validaciones(self):
        _, avisos = taller_report.preparar([renglon(tecnico=None, tecnico_id=None), repuesto(costo=D(0))])
        self.assertEqual(len(avisos), 2)
        self.assertTrue(any('sin técnico' in a for a in avisos))
        self.assertTrue(any('sin costo' in a for a in avisos))
        with self.assertRaises(ValueError):
            taller_report.preparar([renglon(tipo='99999')])
        with self.assertRaises(ValueError):
            taller_report.validar('2026-11-30', '2026-11-01')


class ComparativoTest(unittest.TestCase):
    """Dos períodos: 2025 (base) y 2026."""

    def setUp(self):
        self.erp = ErpFalso([
            # 2025: una línea HONDA y mantenimiento de EDIL
            repuesto(doc_numero=100, fecha=datetime(2025, 5, 2), neto=D(200), iva=D(26), costo=D(80)),
            renglon(doc_numero=100, fecha=datetime(2025, 5, 2), neto=D(100), iva=D(13)),
            # 2026: HONDA baja a la mitad, aparece VULCANO y desaparece el servicio de EDIL
            repuesto(doc_numero=200, fecha=datetime(2026, 5, 2), neto=D(100), iva=D(13), costo=D(50)),
            repuesto(doc_numero=200, fecha=datetime(2026, 5, 3), linea_id=58, linea='VULCANO',
                     neto=D(300), iva=D(39), costo=D(100)),
            renglon(doc_numero=201, fecha=datetime(2026, 5, 4), neto=D(50), iva=D('6.5'),
                    tecnico='PADDY CAMACHO', tecnico_cargo='20101', clase_id=4, clase='TORNERIA'),
        ])

    def comparar(self):
        return taller_report.comparar(('2025-01-01', '2025-12-31'), ('2026-01-01', '2026-12-31'),
                                      connection_factory=self.erp)

    def test_totales_y_variaciones(self):
        d = self.comparar()
        anterior, actual = d['periodos']
        self.assertEqual(anterior['total']['ingreso'], D(261))          # 174 repuesto + 87 servicio
        self.assertEqual(actual['total']['ingreso'], D('391.5'))
        self.assertAlmostEqual(float(d['resumen']['total']['variacion_ingreso']), (391.5 - 261) / 261)
        # La mano de obra cae: 87 -> 43.5
        self.assertAlmostEqual(float(d['resumen']['servicios']['variacion_ingreso']), -0.5)

    def test_lineas_de_ambos_periodos(self):
        d = self.comparar()
        lineas = {g['nombre']: g for g in d['lineas']}
        self.assertEqual(set(lineas), {'HONDA', 'VULCANO'})
        self.assertEqual(lineas['HONDA']['linea_id'], '520')
        self.assertAlmostEqual(float(lineas['HONDA']['variacion_ingreso']), -0.5)
        # VULCANO no existía antes: convención +100 %, igual que en el comparativo de gestiones
        self.assertEqual(lineas['VULCANO']['anterior']['ingreso'], D(0))
        self.assertEqual(lineas['VULCANO']['variacion_ingreso'], D(1))
        self.assertEqual([g['nombre'] for g in d['lineas']], ['VULCANO', 'HONDA'])   # por ingreso actual

    def test_clases_y_tecnicos_incluyen_los_que_desaparecen(self):
        d = self.comparar()
        clases = {g['nombre']: g for g in d['clases']}
        self.assertEqual(set(clases), {'REPUESTOS', 'MANTENIMIENTO', 'TORNERIA'})
        self.assertEqual(clases['MANTENIMIENTO']['actual']['ingreso'], D(0))
        self.assertEqual(clases['MANTENIMIENTO']['variacion_ingreso'], D(-1))   # desapareció: −100 %
        tecnicos = {g['nombre']: g for g in d['tecnicos']}
        self.assertEqual(set(tecnicos), {'EDIL AÑAZGO', 'PADDY CAMACHO'})
        self.assertEqual(tecnicos['PADDY CAMACHO']['cargo'], 'JEFE DE TALLER')


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.cliente = TestClient(main.app)
        self.erp = ErpFalso([renglon(), repuesto(),
                             renglon(doc_tipo='18603', doc_numero=9, fecha=datetime(2026, 10, 2), orden=1),
                             renglon(doc_numero=99, fecha=datetime(2025, 1, 2), orden=2)])
        parche = patch.object(db, 'get_connection', self.erp)
        parche.start()
        self.addCleanup(parche.stop)
        patch.object(config, 'JWT_SECRET', os.environ['JWT_SECRET']).start()

    def cabecera(self, rol='ADMIN'):
        ahora = datetime.now(timezone.utc)
        return {'Authorization': 'Bearer ' + jwt.encode(
            {'sub': 'admin', 'rol': rol, 'iat': ahora, 'exp': ahora + timedelta(hours=1)},
            os.environ['JWT_SECRET'], algorithm='HS256')}

    def test_permisos(self):
        self.assertEqual(self.cliente.get('/api/analitica/taller?desde=2026-01-01&hasta=2026-12-31',
                                          headers=self.cabecera('GERENCIA')).status_code, 403)
        self.assertEqual(self.cliente.get('/api/analitica/taller/sucursales',
                                          headers=self.cabecera('GERENCIA')).status_code, 403)
        self.assertEqual(self.cliente.get('/api/analitica/taller?desde=2026-01-01&hasta=2026-12-31').status_code, 401)

    def test_consulta_filtros_y_excel(self):
        r = self.cliente.get('/api/analitica/taller?desde=2026-01-01&hasta=2026-12-31', headers=self.cabecera())
        self.assertEqual(r.status_code, 200, r.text)
        datos = r.json()
        self.assertEqual(datos['facturas'], 2)                 # la de 2025 queda fuera del período
        self.assertNotIn('detalle', datos)
        self.assertEqual(datos['sucursales'], dict(SUCURSALES))
        una = self.cliente.get('/api/analitica/taller?desde=2026-01-01&hasta=2026-12-31&sucursales=18603',
                               headers=self.cabecera()).json()
        self.assertEqual(una['facturas'], 1)
        self.assertEqual(self.cliente.get('/api/analitica/taller?desde=2026-01-01&hasta=2026-12-31&sucursales=99999',
                                          headers=self.cabecera()).status_code, 400)
        self.assertEqual(self.cliente.get('/api/analitica/taller?desde=2026-12-31&hasta=2026-01-01',
                                          headers=self.cabecera()).status_code, 400)
        linea = self.cliente.get('/api/analitica/taller?desde=2026-01-01&hasta=2026-12-31&linea=520',
                                 headers=self.cabecera()).json()
        self.assertEqual(linea['servicios']['renglones'], 0)   # al filtrar por línea solo quedan repuestos
        self.assertEqual(linea['repuestos']['renglones'], 1)
        x = self.cliente.get('/api/analitica/taller?desde=2026-01-01&hasta=2026-12-31&formato=xlsx',
                             headers=self.cabecera())
        self.assertEqual(x.status_code, 200)
        wb = load_workbook(io.BytesIO(x.content))
        self.assertEqual(wb.sheetnames, ['Resumen', 'Por mes', 'Por clase de trabajo', 'Por sucursal',
                                         'Por técnico', 'Por línea', 'Por cliente', 'Detalle', 'Parámetros'])
        self.assertEqual(wb['Resumen']['D4'].value, 352.13 + 214.98)   # venta neta del período
        self.assertEqual(wb['Detalle'].max_row, 4)   # encabezado + 3 renglones
        self.assertTrue(all(s.lstrip().upper().startswith('SELECT') for s, _ in self.erp.sentencias))

    def test_comparativo_por_api_y_excel(self):
        parametros = 'desde_anterior=2025-01-01&hasta_anterior=2025-12-31&desde=2026-01-01&hasta=2026-12-31'
        self.assertEqual(self.cliente.get(f'/api/analitica/taller/comparativo?{parametros}',
                                          headers=self.cabecera('GERENCIA')).status_code, 403)
        r = self.cliente.get(f'/api/analitica/taller/comparativo?{parametros}', headers=self.cabecera('VENTAS'))
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual([p['desde'] for p in d['periodos']], ['2025-01-01', '2026-01-01'])
        self.assertIn('variacion_ingreso', d['resumen']['total'])
        x = self.cliente.get(f'/api/analitica/taller/comparativo?{parametros}&formato=xlsx',
                             headers=self.cabecera())
        self.assertEqual(x.status_code, 200)
        wb = load_workbook(io.BytesIO(x.content))
        self.assertEqual(wb.sheetnames[:4], ['Comparativo', 'Por línea', 'Por clase de trabajo', 'Por técnico'])
        self.assertEqual(wb['Comparativo']['A2'].value, 'Total · ingreso sin IVA Bs')
        self.assertEqual(self.cliente.get(f'/api/analitica/taller/comparativo?{parametros}&sucursales=99999',
                                          headers=self.cabecera()).status_code, 400)

    def test_ventas_puede_sacar_el_reporte(self):
        r = self.cliente.get('/api/analitica/taller?desde=2026-01-01&hasta=2026-12-31',
                             headers=self.cabecera('VENTAS'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.cliente.get('/api/analitica/taller?desde=2026-01-01&hasta=2026-12-31',
                                          headers=self.cabecera('GERENCIA')).status_code, 403)

    def test_sucursales(self):
        r = self.cliente.get('/api/analitica/taller/sucursales', headers=self.cabecera())
        self.assertEqual(r.json(), dict(SUCURSALES))


if __name__ == '__main__':
    unittest.main()
