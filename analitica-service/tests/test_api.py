"""Pruebas de la API con una conexión simulada (no usan SQL Server real)."""
import io
import os
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D
from pathlib import Path
from unittest.mock import patch

_TMP = tempfile.mkdtemp()
os.environ['ANALITICA_DATA_DIR'] = _TMP
os.environ['JWT_SECRET'] = 'secreto-de-prueba-con-mas-de-32-caracteres'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import jwt
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

import actualizaciones
import comparison_store
import config
import db
import main
import sales_comparison

# Otros archivos de prueba pueden haber importado config antes con otra carpeta.
config.DATA_DIR = Path(_TMP)
config.EXPORT_DIR = Path(_TMP) / 'exportaciones'
config.JWT_SECRET = os.environ['JWT_SECRET']
config.preparar_directorios()
comparison_store.DATABASE_PATH = Path(_TMP) / 'comparativos_local.sqlite3'
sales_comparison.CONFIG_PATH = Path(_TMP) / 'comparativos_config.json'
actualizaciones.BITACORA = Path(_TMP) / 'bitacora_actualizaciones.jsonl'


def token(rol='ADMIN', usuario='admin'):
    ahora = datetime.now(timezone.utc)
    return jwt.encode({'sub': usuario, 'rol': rol, 'iat': ahora, 'exp': ahora + timedelta(hours=1)},
                      os.environ['JWT_SECRET'], algorithm='HS256')


def cabecera(rol='ADMIN'):
    return {'Authorization': 'Bearer ' + token(rol)}


class Cursor:
    def __init__(self, conn):
        self.conn, self.rows, self.description, self.rowcount = conn, [], [], -1

    def execute(self, sql, *params):
        self.conn.sentencias.append((sql, params))
        columnas, filas = self.conn.responder(sql, params)
        self.description = [(c,) for c in columnas]
        self.rows = list(filas)
        self.rowcount = self.conn.afectadas if sql.lstrip().upper().startswith('UPDATE') else -1

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class Conexion:
    def __init__(self, responder, afectadas=1):
        self.responder, self.afectadas = responder, afectadas
        self.sentencias, self.confirmada, self.revertida, self.cerrada = [], False, False, False

    def cursor(self):
        return Cursor(self)

    def commit(self):
        self.confirmada = True

    def rollback(self):
        self.revertida = True

    def close(self):
        self.cerrada = True

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def updates(self):
        return [s for s in self.sentencias if s[0].lstrip().upper().startswith('UPDATE')]


VENTA = ['document_type', 'document_id', 'warehouse', 'sale_date', 'product_id', 'quantity', 'list_unit_price',
         'discount', 'net_sale', 'vat', 'line_id', 'line_name', 'matches', 'kardex_quantity', 'kardex_cost']


DEVOLUCION = ['document_type', 'document_id', 'warehouse', 'sale_date', 'origin_type', 'origin_id',
              'product_id', 'quantity', 'net_sale', 'vat', 'cost', 'line_id', 'line_name']


def ventas(sql, params):
    """ERP simulado: una venta por gestión y, en 2026, una devolución parcial."""
    anio = params[2].year
    if 'vtdevpro' in sql:
        if anio != 2026:
            return DEVOLUCION, []
        return DEVOLUCION, [('10101', 1944, '05494', datetime(anio, 1, 20), '09007', 1, 7237,
                             D('1'), D('300'), D('39'), D('100'), 398, 'LEO')]
    monto = D('1000') if anio == 2025 else D('1500')
    return VENTA, [('09007', 1, '05494', datetime(anio, 1, 5), 7237, D('2'), D('500'), D('0'), monto,
                    D('130'), 398, 'LEO', 1, D('-2'), D('-400'))]


def excel(filas):
    wb = Workbook()
    sh = wb.active
    sh.append(['codigo', 'valor'])
    for fila in filas:
        sh.append(fila)
    datos = io.BytesIO()
    wb.save(datos)
    return {'archivo': ('cambios.xlsx', datos.getvalue(),
                        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.cliente = TestClient(main.app)

    def con(self, conexion):
        return patch.object(db, 'get_connection', lambda database=None: conexion)

    def test_salud_es_publica_y_el_resto_exige_token(self):
        self.assertEqual(self.cliente.get('/api/analitica/salud').status_code, 200)
        self.assertEqual(self.cliente.get('/api/analitica/sistema').status_code, 401)
        self.assertEqual(self.cliente.get('/api/analitica/sistema',
                                          headers={'Authorization': 'Bearer no-es-un-token'}).status_code, 401)

    def test_matriz_de_permisos_por_rol(self):
        """ADMIN todo; VENTAS solo comparativos; GERENCIA solo distribuidores."""
        rutas = {
            'comparativos': ('get', '/api/analitica/comparativos/config'),
            'distribuidores': ('get', '/api/analitica/distribuidores/padron'),
            'gestion': ('get', '/api/analitica/reportes/linea?linea=398&desde=2026-01-01'),
            'inventario': ('get', '/api/analitica/productos/buscar?q=bomba'),
            'dataset': ('get', '/api/analitica/trabajos/no-existe'),
            'actualizaciones': ('get', '/api/analitica/actualizaciones/bitacora'),
        }
        esperado = {
            'ADMIN': set(rutas),
            'VENTAS': {'comparativos'},
            'GERENCIA': {'distribuidores'},
            'VENDEDOR': set(),   # rol antiguo: ya no existe
            '': set(),
        }

        def responder(sql, params):
            return ['customer_id', 'customer_name', 'customer_status'], []
        for rol, permitidas in esperado.items():
            for nombre, (metodo, ruta) in rutas.items():
                with self.con(Conexion(responder)):
                    estado = getattr(self.cliente, metodo)(ruta, headers=cabecera(rol)).status_code
                if nombre in permitidas:
                    self.assertNotIn(estado, (401, 403), f'{rol} debería entrar a {nombre}')
                else:
                    self.assertEqual(estado, 403, f'{rol} NO debería entrar a {nombre}')

    def test_escrituras_solo_admin(self):
        for rol in ('VENTAS', 'GERENCIA'):
            r = self.cliente.post('/api/analitica/actualizaciones/precios/vista-previa',
                                  files=excel([[7237, 1]]), headers=cabecera(rol))
            self.assertEqual(r.status_code, 403)
            r = self.cliente.post('/api/analitica/dataset-ia', headers=cabecera(rol),
                                  json={'codigos': '7237', 'desde': '2026-01-01', 'hasta': '2026-01-02'})
            self.assertEqual(r.status_code, 403)
        # Un rol no puede usar el módulo del otro.
        self.assertEqual(self.cliente.put('/api/analitica/comparativos/origenes/398', json={'origin': 'Nacional'},
                                          headers=cabecera('GERENCIA')).status_code, 403)

    def test_sistema_informa_los_permisos_del_rol(self):
        self.assertEqual(self.cliente.get('/api/analitica/sistema', headers=cabecera('VENDEDOR')).status_code, 403)
        self.assertEqual(self.cliente.get('/api/analitica/sistema', headers=cabecera('VENTAS')).json()['permisos'],
                         ['comparativos', 'taller'])
        self.assertEqual(self.cliente.get('/api/analitica/sistema', headers=cabecera('GERENCIA')).json()['permisos'],
                         ['distribuidores', 'inventario'])
        r = self.cliente.get('/api/analitica/sistema', headers=cabecera())
        self.assertEqual(r.json()['permisos'], ['actualizaciones', 'cartera', 'comparativos', 'distribuidores',
                                                'gestion', 'inventario', 'taller'])
        self.assertEqual(r.json()['base'], db.database_name())

    def test_comparativo_consulta_clasifica_y_exporta(self):
        cuerpo = {'warehouse': '05494', 'periods': [
            {'year': '2024', 'start': '2024-01-01', 'end': '2024-01-31', 'rate': '6.96', 'enabled': False},
            {'year': '2025', 'start': '2025-01-01', 'end': '2025-01-31', 'rate': '10', 'enabled': True},
            {'year': '2026', 'start': '2026-01-01', 'end': '2026-01-31', 'rate': '10', 'enabled': True}]}
        conexion = Conexion(ventas)
        with self.con(conexion):
            r = self.cliente.post('/api/analitica/comparativos/consultar', json=cuerpo, headers=cabecera())
            self.assertEqual(r.status_code, 200, r.text)
            datos = r.json()
            self.assertEqual([p['year'] for p in datos['periods']], [2025, 2026])
            # margen = venta - IVA - costo kardex (400/2 * 2)
            self.assertAlmostEqual(datos['periods'][0]['margin'], 1000 - 130 - 400)
            self.assertAlmostEqual(datos['periods'][0]['returns'], 0)
            # 2026 tiene una devolución de 300: venta neta 1200 y margen neto
            # 970 − (300 − 39 − 100).
            self.assertAlmostEqual(datos['periods'][1]['sales'], 1200)
            self.assertAlmostEqual(datos['periods'][1]['margin'], 809)
            self.assertAlmostEqual(datos['periods'][1]['returns'], 300)
            self.assertAlmostEqual(datos['rankings'][1]['lines'][0]['growth'], (809 - 470) / 470)
            self.assertEqual(datos['lineas'][0]['origin'], 'Sin clasificar')
            sin_clasificar = self.cliente.post('/api/analitica/comparativos/exportar', json=cuerpo, headers=cabecera())
            self.assertEqual(sin_clasificar.status_code, 400)
            self.assertEqual(self.cliente.put('/api/analitica/comparativos/origenes/398',
                                              json={'origin': 'Importada'}, headers=cabecera()).status_code, 200)
            consultas = len(conexion.sentencias)
            archivo = self.cliente.post('/api/analitica/comparativos/exportar', json=cuerpo, headers=cabecera())
            self.assertEqual(archivo.status_code, 200, archivo.text)
            self.assertEqual(len(conexion.sentencias), consultas, 'la exportación reutiliza la consulta')
        libro = load_workbook(io.BytesIO(archivo.content))
        self.assertIn('Top 10 por margen', libro.sheetnames)
        detalle = libro['Detalle de cálculo']
        self.assertEqual(detalle.cell(1, 2).value, 'Movimiento')
        movimientos = [f[1] for f in detalle.iter_rows(min_row=2, values_only=True)]
        self.assertEqual(movimientos.count('Devolución'), 1)
        self.assertIn('Devoluciones', [f[0] for f in libro['Parámetros'].iter_rows(values_only=True)])
        self.assertFalse(conexion.confirmada)
        guardado = self.cliente.get('/api/analitica/comparativos/config', headers=cabecera()).json()
        self.assertEqual(guardado['origins'], {'398': 'Importada'})
        self.assertEqual(len(guardado['periods']), 3)

    def test_distribuidores(self):
        columnas = ['customer_id', 'line_id', 'line_name', 'sales', 'detail_count', 'amount_count']

        def responder(sql, params):
            if 'ccmaecli' in sql:
                return ['customer_id', 'customer_name', 'customer_status'], [(10, 'Ferretería Sur', '91001')]
            if 'vtdevpro' in sql:   # el distribuidor devolvió 100 de sus 300
                return columnas, [(10, 398, 'LEO', D('100'), 1, 1)]
            return columnas, [(10, 398, 'LEO', D('300'), 1, 1), (99, 398, 'LEO', D('700'), 2, 2)]
        with self.con(Conexion(responder)):
            r = self.cliente.get('/api/analitica/distribuidores/ventas?desde=2026-01-01&hasta=2026-01-31',
                                 headers=cabecera())
            self.assertEqual(r.status_code, 200, r.text)
            # Netas: 200 de 900 (el total también baja por la devolución).
            self.assertAlmostEqual(r.json()['share'], 200 / 900)
            self.assertAlmostEqual(r.json()['distributor_sales'], 200)
            self.assertAlmostEqual(r.json()['total'], 900)
            x = self.cliente.get('/api/analitica/distribuidores/padron?formato=xlsx', headers=cabecera())
            self.assertEqual(x.status_code, 200)
            self.assertEqual(load_workbook(io.BytesIO(x.content)).sheetnames, ['Todos los distribuidores', 'Parámetros'])
            mal = self.cliente.get('/api/analitica/distribuidores/ventas?desde=2026-02-01&hasta=2026-01-31',
                                   headers=cabecera())
            self.assertEqual(mal.status_code, 400)

    def test_inventario(self):
        def responder(sql, params):
            if 'cobtcamb' in sql:
                return ['oficial', 'venta', 'fecha'], [(D('12.1'), D('12.1'), datetime(2026, 12, 21))]
            if 'vtdevpro' in sql or 'TOP 15' in sql:
                return [], []
            if 'ivalmpro' in sql and 'vtdlipre' in sql:        # consignación
                return (['producto', 'almacen', 'stock', 'costo_unitario', 'costo_total', 'linea',
                         'linea_nombre', 'descripcion', 'precio', 'moneda'],
                        [(1, '05414', D('2'), D('100'), D('200'), 398, 'LEO', 'Bomba', D('50'), '90101')])
            if 'ivalmpro' in sql:
                return (['producto', 'almacen', 'stock', 'disponible', 'comprometido', 'costo_unitario',
                         'costo_total', 'costo_total_usd', 'linea', 'linea_nombre', 'descripcion',
                         'codigo_fabrica', 'estado'],
                        [(1, '05494', D('10'), D('10'), D('0'), D('100'), D('1000'), D('100'), 398,
                          'LEO', 'Bomba', 'F-1', '05201')])
            if "ivkpctra='05605'" in sql and 'MAX(k.ivkpftra)' in sql:
                return ['producto', 'ultima'], [(1, datetime(2026, 12, 1))]
            if "ivkpctra='05605'" in sql:
                return (['producto', 'almacen', 'unidades', 'costo_vendido', 'costo_vendido_usd',
                         'salidas', 'linea', 'linea_nombre', 'descripcion'],
                        [(1, '05494', D('366'), D('3660'), D('366'), 5, 398, 'LEO', 'Bomba')])
            if "ivkpctra='05502'" in sql:
                return ['linea', 'documento', 'dia', 'costo'], [(398, '04601', '20260101', D('5000'))]
            return [], []
        with self.con(Conexion(responder)):
            r = self.cliente.get('/api/analitica/inventario?meses=12', headers=cabecera())
            self.assertEqual(r.status_code, 200, r.text)
            datos = r.json()
            self.assertAlmostEqual(datos['total']['costo'], 1000)
            self.assertAlmostEqual(datos['lineas'][0]['dias_inventario'], 100, places=0)
            # 100 USD de stock a 12,10 son 1.210 Bs contra 1.000 del libro.
            self.assertAlmostEqual(datos['valorizacion']['costo_reposicion'], 1210)
            self.assertAlmostEqual(datos['valorizacion']['brecha'], 210)
            self.assertAlmostEqual(datos['valorizacion']['tenencia_realizada'], 768.6)
            con_otro = self.cliente.get('/api/analitica/inventario?tipo_cambio=6.96', headers=cabecera())
            self.assertAlmostEqual(con_otro.json()['valorizacion']['costo_reposicion'], 696)
            c = self.cliente.get('/api/analitica/inventario/consignacion', headers=cabecera())
            self.assertEqual(c.status_code, 200, c.text)
            self.assertAlmostEqual(c.json()['total_precio'], 100)   # 50 Bs x 2 unidades
            e = self.cliente.get('/api/analitica/inventario/exactitud', headers=cabecera())
            self.assertEqual(e.status_code, 200, e.text)
            malo = self.cliente.get('/api/analitica/inventario?factor=0', headers=cabecera())
            self.assertEqual(malo.status_code, 400)
        # Ventas no entra a inventario; gerencia sí.
        self.assertEqual(self.cliente.get('/api/analitica/inventario',
                                          headers=cabecera('VENTAS')).status_code, 403)

    def test_dataset_en_segundo_plano(self):
        def responder(sql, params):
            if 'FROM ivproduc' in sql:
                return ['product_id', 'factory_code', 'description', 'line_id'], [(7237, 'F1', 'Bomba', 398)]
            return ['movement_id'], []
        ayer = (date.today() - timedelta(days=1)).isoformat()
        with self.con(Conexion(responder)):
            r = self.cliente.post('/api/analitica/dataset-ia', headers=cabecera(),
                                  json={'codigos': '7237', 'desde': '2026-01-01', 'hasta': ayer})
            self.assertEqual(r.status_code, 200, r.text)
            clave = r.json()['id']
            for _ in range(100):
                estado = self.cliente.get(f'/api/analitica/trabajos/{clave}', headers=cabecera()).json()
                if estado['estado'] != 'en_curso':
                    break
                time.sleep(0.05)
        self.assertEqual(estado['estado'], 'terminado', estado)
        self.assertNotIn(_TMP, estado['mensaje'])
        archivo = self.cliente.get(f'/api/analitica/trabajos/{clave}/archivo', headers=cabecera())
        self.assertIn('Productos', load_workbook(io.BytesIO(archivo.content)).sheetnames)


class ActualizacionesTest(unittest.TestCase):
    def setUp(self):
        self.cliente = TestClient(main.app)
        if actualizaciones.BITACORA.exists():
            actualizaciones.BITACORA.write_text('', encoding='utf-8')

    @staticmethod
    def precios(sql, params):
        if sql.startswith('SELECT') and params[0] == '7237':
            return ['l', 'p', 'm'], [(1, D('10'), '90102'), (2, D('10'), '90102')]
        return ['l', 'p', 'm'], []

    def enviar(self, ruta, conexion, filas, permitir=True, separar=False, **datos):
        lectura = Conexion(conexion.responder) if separar else conexion
        self.lectura = lectura
        with patch.object(db, 'get_connection', lambda database=None: lectura), \
                patch.object(db, 'get_write_connection', lambda database=None: conexion), \
                patch.object(config, 'PERMITIR_ESCRITURA_ERP', permitir):
            return self.cliente.post('/api/analitica/actualizaciones/' + ruta, files=excel(filas),
                                     data=datos, headers=cabecera())

    def test_vista_previa_no_escribe(self):
        conexion = Conexion(self.precios)
        r = self.enviar('precios/vista-previa', conexion, [[7237, 12.5], [8000, 3]])
        self.assertEqual(r.status_code, 200, r.text)
        datos = r.json()
        self.assertEqual((datos['listas'], datos['no_encontradas'], datos['con_error']), (1, 1, 0))
        self.assertEqual(datos['filas'][0]['cambios'][0], {'campo': 'Precio lista 1', 'lista': 1, 'anterior': 10.0,
                                                           'nuevo': 12.5, 'moneda_anterior': '90102'})
        self.assertEqual(conexion.updates(), [])
        self.assertFalse(conexion.confirmada)

    def test_aplicar_bloqueado_si_el_servidor_no_lo_permite(self):
        conexion = Conexion(self.precios)
        r = self.enviar('precios/aplicar', conexion, [[7237, 12.5]], permitir=False)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(conexion.sentencias, [])

    def test_aplicar_precios_actualiza_y_registra(self):
        conexion = Conexion(self.precios)
        r = self.enviar('precios/aplicar', conexion, [[7237, 12.5], [8000, 3]])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([(s[1][0], s[1][1], s[1][2], s[1][3]) for s in conexion.updates()],
                         [(D('12.5'), '90102', 1, '7237'), (D('12.5'), '90102', 2, '7237')])
        self.assertTrue(conexion.confirmada)
        bitacora = self.cliente.get('/api/analitica/actualizaciones/bitacora', headers=cabecera()).json()
        self.assertEqual((bitacora[0]['usuario'], bitacora[0]['tipo'], bitacora[0]['registros_afectados']),
                         ('admin', 'precios', 2))

    def test_fila_invalida_no_aplica_nada(self):
        conexion = Conexion(self.precios)
        r = self.enviar('precios/aplicar', conexion, [[7237, 12.5], [7238, 'abc'], [7237, 9]])
        self.assertEqual(r.status_code, 400)
        self.assertEqual(conexion.updates(), [])
        self.assertFalse(conexion.confirmada)
        self.assertTrue(conexion.revertida)

    def test_costos_exigen_tipo_de_cambio_y_calculan_como_antes(self):
        def costos(sql, params):
            return ['s', 'a', 'b', 'c', 'd'], [(D('3'), D('1'), D('9.78'), D('3'), D('29.34'))]
        conexion = Conexion(costos)
        self.assertEqual(self.enviar('costos/aplicar', conexion, [[7237, 2]]).status_code, 400)
        r = self.enviar('costos/aplicar', conexion, [[7237, 2]], tipo_cambio='9.78')
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(conexion.updates()[0][1],
                         (D('2'), D('19.5600'), D('6.0000'), D('58.6800'), '98101', '7237', '05494'))

    def test_vista_previa_usa_lectura_y_aplicar_usa_escritura(self):
        escritura = Conexion(self.precios)
        self.enviar('precios/vista-previa', escritura, [[7237, 12.5]], separar=True)
        self.assertEqual(escritura.sentencias, [], 'la vista previa no toca la conexión de escritura')
        self.assertTrue(self.lectura.sentencias)
        self.enviar('precios/aplicar', escritura, [[7237, 12.5]], separar=True)
        self.assertEqual(len(escritura.updates()), 2)
        self.assertEqual(self.lectura.sentencias, [], 'aplicar no usa la conexión de lectura')

    def test_sin_usuario_de_escritura_no_se_aplica(self):
        lectura = Conexion(self.precios)
        with patch.object(db, 'get_connection', lambda database=None: lectura), \
                patch.dict(os.environ, {'DB_WRITE_USER': ''}), \
                patch.object(config, 'PERMITIR_ESCRITURA_ERP', True):
            r = self.cliente.post('/api/analitica/actualizaciones/precios/aplicar', files=excel([[7237, 12.5]]),
                                  headers=cabecera())
        self.assertEqual(r.status_code, 400)
        self.assertIn('usuario de escritura', r.json()['detail'])
        self.assertEqual(lectura.sentencias, [])

    def test_descripciones(self):
        def responder(sql, params):
            return ['d'], [('Bomba vieja   ',)]
        conexion = Conexion(responder)
        r = self.enviar('descripciones/aplicar', conexion, [[7237, 'Bomba nueva']])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['filas'][0]['cambios'][0]['anterior'], 'Bomba vieja')
        self.assertEqual(conexion.updates()[0][1], ('Bomba nueva', '98101', '7237'))


if __name__ == '__main__':
    unittest.main()
