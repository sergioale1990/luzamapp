"""Cartera, resumen y tablero de distribuidores. Usa SQLite y un ERP simulado."""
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
os.environ.pop('CATALOGO_DB_HOST', None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import jwt
from fastapi.testclient import TestClient

import almacen
import cartera
import config
import db
import dist_resumen
import dist_tablero
import main

HOY = date(2026, 11, 12)


def venta(cliente, fecha, monto, linea=398, nombre='LEO', almacen_='05494', vendedor=7, costo=None, cantidad=2):
    """Renglón como lo devuelve DETALLE_SQL. costo=None simula kardex sin movimientos."""
    monto = D(str(monto))
    return dict(customer_id=cliente, seller=vendedor, document_type='09007', document_id=1, warehouse=almacen_,
                sale_date=fecha, product_id=1, quantity=D(cantidad), net_sale=monto, vat=monto * D('0.13'),
                line_id=linea, line_name=nombre, matches=0 if costo is None else 1,
                kardex_quantity=None if costo is None else D(-cantidad),
                kardex_cost=None if costo is None else D(str(-costo)))


def devolucion(cliente, fecha, monto, linea=398, nombre='LEO', almacen_='05494', vendedor=7, costo=None, cantidad=1):
    """Nota de crédito como la devuelve DEVOLUCIONES_SQL: el cliente, el asesor y
    el almacén son los de la venta de origen, y el costo viene en la propia nota
    (costo=None simula una nota sin costo utilizable)."""
    monto = D(str(monto))
    return dict(customer_id=cliente, seller=vendedor, document_type='10101', document_id=1, warehouse=almacen_,
                return_date=fecha, product_id=1, quantity=D(cantidad), net_sale=monto, vat=monto * D('0.13'),
                cost=None if costo is None else D(str(costo)), line_id=linea, line_name=nombre)


# Registro de personas del ERP (epersona): de ahí salen los nombres de los
# vendedores. 2882 no está: ese código debe mostrarse sin nombre.
PERSONAS = [(7, 'VICTOR ARANDA  '), (11, 'CAROLINA PAZ'), (3470, 'MARTIN SORUCO'), (99, '   ')]


class ErpFalso:
    """Devuelve los renglones cuyo cliente y fecha entran en la consulta."""
    def __init__(self, renglones, fallar=False, personas=PERSONAS, devoluciones=()):
        self.renglones, self.fallar, self.sentencias = renglones, fallar, []
        self.personas, self.devoluciones = personas, list(devoluciones)

    def __call__(self, database=None):
        return self

    def cursor(self):
        return self

    def execute(self, sql, *p):
        self.sentencias.append(sql)
        if self.fallar:
            raise RuntimeError('ERP no disponible')
        if 'FROM epersona' in sql:
            if self.personas is None:
                raise RuntimeError('El usuario no tiene permiso sobre epersona')
            self.description = [('person_id',), ('person_name',)]
            self._filas = list(self.personas)
            return
        desde, hasta = p[-2], p[-1]
        if 'vtdevpro' in sql:
            dentro = [r for r in self.devoluciones if desde <= r['return_date'].date() < hasta]
            if 'GROUP BY' in sql:   # TOTALES_DEV_SQL: devoluciones de todos los clientes
                totales = {}
                for r in dentro:
                    k = (r['return_date'].year, r['return_date'].month, r['warehouse'])
                    totales[k] = totales.get(k, D(0)) + r['net_sale']
                self.description = [('anio',), ('mes',), ('warehouse',), ('sales',)]
                self._filas = [(*k, v) for k, v in totales.items()]
            else:
                clientes = {str(x) for x in p[4:-2]}
                filas = [r for r in dentro if str(r['customer_id']) in clientes]
                self.description = [(k,) for k in devolucion(1, datetime(2026, 1, 1), 1)]
                self._filas = [tuple(r.values()) for r in filas]
            return
        if 'OUTER APPLY' in sql:
            clientes = {str(x) for x in p[4:-2]}
            filas = [r for r in self.renglones if str(r['customer_id']) in clientes
                     and desde <= r['sale_date'].date() < hasta]
            self.description = [(k,) for k in venta(1, datetime(2026, 1, 1), 1)]
            self._filas = [tuple(r.values()) for r in filas]
        else:
            totales = {}
            for r in self.renglones:
                if desde <= r['sale_date'].date() < hasta:
                    k = (r['sale_date'].year, r['sale_date'].month, r['warehouse'])
                    totales[k] = totales.get(k, D(0)) + r['net_sale']
            self.description = [('anio',), ('mes',), ('warehouse',), ('sales',)]
            self._filas = [(*k, v) for k, v in totales.items()]

    def fetchall(self):
        return self._filas

    def close(self):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        parche = patch.object(config, 'DATA_DIR', Path(self.dir))
        parche.start()
        self.addCleanup(parche.stop)
        self.conn = almacen.conexion()
        self.addCleanup(self.conn.close)
        cartera.sembrar_si_vacia(self.conn)


class CarteraTest(Base):
    def test_carga_inicial_desde_la_hoja(self):
        dist = cartera.listar_distribuidores(self.conn)
        self.assertEqual(len(dist), 61)
        self.assertEqual(len(cartera.listar_asesores(self.conn)), 8)
        por_codigo = {d['codigo']: d for d in dist}
        # TECMAINS: caso especial resuelto por Sergio -> La Paz, Carolina.
        self.assertEqual((por_codigo['23418']['ciudad'], por_codigo['23418']['asesor'], por_codigo['23418']['sucursal']),
                         ('La Paz', 'Carolina', 'LA PAZ'))
        # Ciudad y sucursal son cosas distintas: Santa Cruz se atiende desde Tarija.
        self.assertEqual((por_codigo['1643']['ciudad'], por_codigo['1643']['sucursal']), ('Santa Cruz', 'TARIJA'))
        self.assertEqual(por_codigo['12541']['asesor'], 'Daniela')
        self.assertEqual(cartera.sembrar_si_vacia(self.conn), 0, 'no vuelve a cargar si ya hay datos')

    def test_la_sucursal_sigue_al_asesor(self):
        asesores = {a['nombre']: a for a in cartera.listar_asesores(self.conn)}
        cartera.guardar_distribuidor(self.conn, dict(nombre='TRICON', ciudad='Sucre', asesor_id=asesores['Martin']['id']),
                                     'admin', '1603')
        d = next(x for x in cartera.listar_distribuidores(self.conn) if x['codigo'] == '1603')
        self.assertEqual((d['asesor'], d['sucursal'], d['actualizado_por']), ('Martin', 'SUCRE', 'admin'))

    def test_validaciones(self):
        ids = {a['nombre']: a['id'] for a in cartera.listar_asesores(self.conn)}
        with self.assertRaises(ValueError):   # repetido
            cartera.guardar_distribuidor(self.conn, dict(codigo='1603', nombre='X', ciudad='Tarija', asesor_id=ids['Victor']), 'a')
        with self.assertRaises(ValueError):   # asesor inexistente
            cartera.guardar_distribuidor(self.conn, dict(codigo='999', nombre='X', ciudad='Tarija', asesor_id=12345), 'a')
        with self.assertRaises(ValueError):   # sucursal inválida
            cartera.guardar_asesor(self.conn, dict(nombre='Nuevo', sucursal='COCHABAMBA'))
        with self.assertRaises(ValueError):   # nombre repetido
            cartera.guardar_asesor(self.conn, dict(nombre='victor', sucursal='TARIJA'))
        with self.assertRaises(ValueError):   # no se desactiva un asesor con cartera
            cartera.guardar_asesor(self.conn, dict(nombre='Victor', sucursal='TARIJA', activo=False), ids['Victor'])
        cartera.guardar_asesor(self.conn, dict(nombre='Martin', sucursal='SUCRE', activo=False), ids['Martin'])
        cartera.guardar_distribuidor(self.conn, dict(codigo='999', nombre='Nuevo', ciudad='Oruro', asesor_id=ids['Pablo']), 'a')
        self.assertEqual(len(cartera.listar_distribuidores(self.conn, solo_activos=True)), 62)

    def test_conciliacion_con_lista_2_del_erp(self):
        padron = {'1603': dict(name='TRICON', status='91001'), '47': dict(name='ALBERTO ICHAZO', status='91001')}
        r = cartera.conciliar(self.conn, padron)
        self.assertEqual([x['codigo'] for x in r['sin_clasificar']], ['47'])
        self.assertEqual(len(r['sin_lista2']), 60)


class ResumenTest(Base):
    def test_margen_y_renglones_sin_costo(self):
        filas = [venta(1603, datetime(2026, 3, 5), 1000, costo=400),
                 venta(1603, datetime(2026, 3, 9), 500),                       # sin kardex
                 venta(1603, datetime(2026, 3, 9), 200, linea=441, nombre='STIHL B', costo=100),
                 venta(1603, datetime(2026, 3, 10), 300, linea=45, nombre='STIHL A', costo=100)]
        filas.append(dict(venta(1603, datetime(2026, 3, 11), 1), net_sale=None))
        acumulado, omitidos = dist_resumen.resumir(filas)
        self.assertEqual(omitidos, 1)
        leo = acumulado[('2026-03', '1603', '05494', '398', '7')]
        self.assertEqual(leo['ventas'], D('1500'))
        self.assertEqual(leo['margen'], D('1000') - D('130') - D('400'))   # solo el renglón con costo
        self.assertEqual(leo['ventas_sin_costo'], D('500'))
        stihl = acumulado[('2026-03', '1603', '05494', '45', '7')]
        self.assertEqual((stihl['linea_nombre'], stihl['ventas'], stihl['renglones']), ('STIHL', D('500'), 2))

    def test_devoluciones_restan_venta_y_margen_del_mismo_grupo(self):
        acumulado, _ = dist_resumen.resumir([venta(1603, datetime(2026, 3, 5), 1000, costo=400)])
        # Nota de crédito de abril por una venta de marzo: resta en abril.
        _, omitidos = dist_resumen.resumir_devoluciones(
            [devolucion(1603, datetime(2026, 4, 2), 1000, costo=400)], acumulado)
        self.assertEqual(omitidos, 0)
        marzo = acumulado[('2026-03', '1603', '05494', '398', '7')]
        abril = acumulado[('2026-04', '1603', '05494', '398', '7')]
        self.assertEqual(marzo['ventas'], D('1000'))
        self.assertEqual(abril['ventas'], D('-1000'))
        self.assertEqual(abril['margen'], -(D('1000') - D('130') - D('400')))
        self.assertEqual(abril['renglones'], 1)

    def test_devolucion_del_mismo_mes_deja_el_grupo_en_cero(self):
        acumulado, _ = dist_resumen.resumir([venta(1603, datetime(2026, 3, 5), 1000, costo=400)])
        dist_resumen.resumir_devoluciones([devolucion(1603, datetime(2026, 3, 20), 1000, costo=400)], acumulado)
        grupo = acumulado[('2026-03', '1603', '05494', '398', '7')]
        self.assertEqual((grupo['ventas'], grupo['margen']), (D('0'), D('0')))

    def test_devolucion_sin_costo_resta_la_venta_y_no_el_margen(self):
        acumulado, _ = dist_resumen.resumir([venta(1603, datetime(2026, 3, 5), 1000, costo=400)])
        dist_resumen.resumir_devoluciones([devolucion(1603, datetime(2026, 3, 20), 300)], acumulado)
        grupo = acumulado[('2026-03', '1603', '05494', '398', '7')]
        self.assertEqual(grupo['ventas'], D('700'))
        self.assertEqual(grupo['margen'], D('1000') - D('130') - D('400'))   # intacto
        self.assertEqual(grupo['ventas_sin_costo'], D('300'))

    def test_devolucion_sin_importe_se_omite_sin_detener_la_carga(self):
        sin_importe = dict(devolucion(1603, datetime(2026, 3, 20), 1), net_sale=None)
        acumulado, omitidos = dist_resumen.resumir_devoluciones([sin_importe])
        self.assertEqual((omitidos, acumulado), (1, {}))

    def test_nombres_de_vendedores(self):
        erp = ErpFalso([venta(1603, datetime(2026, 3, 5), 1000, costo=400, vendedor=7),
                        venta(1603, datetime(2026, 4, 5), 500, costo=200, vendedor=2882)])
        dist_resumen.reconstruir('admin', erp, HOY)
        # Solo se guardan los códigos que vendieron y tienen nombre con texto.
        self.assertEqual(dist_resumen.leer_vendedores(self.conn), {'7': 'VICTOR ARANDA'})

    def test_sin_acceso_a_personas_la_carga_igual_termina(self):
        erp = ErpFalso([venta(1603, datetime(2026, 3, 5), 1000, costo=400)], personas=None)
        r = dist_resumen.reconstruir('admin', erp, HOY)
        self.assertEqual(r['estado'], 'OK')
        self.assertIn('nombres de los vendedores', r['mensaje'])
        self.assertEqual(dist_resumen.leer_vendedores(self.conn), {})
        self.assertEqual(len(dist_resumen.leer_resumen(self.conn)), 1, 'las ventas sí se guardan')

    def test_reconstruir_reemplaza_y_conserva_ante_error(self):
        erp = ErpFalso([venta(1603, datetime(2026, 3, 5), 1000, costo=400),
                        venta(1603, datetime(2025, 3, 5), 800, costo=300),
                        venta(1603, datetime(2023, 3, 5), 999, costo=1),       # fuera de la historia (3 años)
                        venta(55555, datetime(2026, 3, 6), 9000, costo=1)])    # no es distribuidor
        r = dist_resumen.reconstruir('admin', erp, HOY)
        self.assertEqual(r['estado'], 'OK')
        resumen = dist_resumen.leer_resumen(self.conn)
        self.assertEqual(sorted((f['mes'], f['ventas']) for f in resumen), [('2025-03', D('800')), ('2026-03', D('1000'))])
        self.assertEqual(dist_resumen.leer_totales(self.conn)[('2026-03', '05494')], D('10000'))
        self.assertTrue(all(s.lstrip().upper().startswith('SELECT') for s in erp.sentencias))
        with self.assertRaises(RuntimeError):
            dist_resumen.reconstruir('admin', ErpFalso([], fallar=True), HOY)
        self.assertEqual(len(dist_resumen.leer_resumen(self.conn)), 2, 'ante un error se conserva el resumen anterior')
        carga = dist_resumen.ultima_carga(self.conn)
        self.assertEqual((carga['ultima']['estado'], carga['ultima_correcta']['estado']), ('ERROR', 'OK'))
        self.assertFalse(dist_resumen.en_curso())

    def test_reconstruir_netea_las_devoluciones_y_tambien_el_total(self):
        erp = ErpFalso([venta(1603, datetime(2026, 3, 5), 1000, costo=400),
                        venta(55555, datetime(2026, 3, 6), 9000, costo=1)],   # no es distribuidor
                       devoluciones=[devolucion(1603, datetime(2026, 3, 20), 250, costo=100),
                                     devolucion(55555, datetime(2026, 3, 21), 1000, costo=100)])
        self.assertEqual(dist_resumen.reconstruir('admin', erp, HOY)['estado'], 'OK')
        resumen = dist_resumen.leer_resumen(self.conn)
        self.assertEqual([(f['mes'], f['ventas']) for f in resumen], [('2026-03', D('750'))])
        self.assertEqual(resumen[0]['margen'], (D('1000') - D('130') - D('400')) - (D('250') - D('32.5') - D('100')))
        # El denominador de la participación baja por las devoluciones de todos
        # los clientes: 10000 vendidos menos 1250 devueltos.
        self.assertEqual(dist_resumen.leer_totales(self.conn)[('2026-03', '05494')], D('8750'))


class TableroTest(unittest.TestCase):
    ULTIMO = '2026-10'

    def meses(self, inicio, n, monto):
        return {dist_tablero.sumar_meses(inicio, i): D(monto) for i in range(n)}

    def test_variacion_sin_base_positiva_es_na(self):
        self.assertEqual(dist_tablero.variacion(D('150'), D('100')), D('0.5'))
        for base in (D('0'), D('-100')):
            with self.subTest(base=base):
                self.assertIsNone(dist_tablero.variacion(D('150'), base))

    def test_segmentos(self):
        s = lambda ventas, mediana=D('1000'): dist_tablero.segmentar(ventas, self.ULTIMO, mediana)
        self.assertEqual(s({})['segmento'], 'SIN_COMPRAS')
        constante = self.meses('2024-11', 24, 200)
        self.assertEqual(s(constante)['segmento'], 'CONSOLIDADO')
        self.assertEqual(s(constante, D('5000'))['segmento'], 'POR_FORTALECER')   # constante pero bajo la mediana
        self.assertEqual(s({'2026-03': D(900), '2026-09': D(900)})['segmento'], 'POR_FORTALECER')   # irregular
        dejo = self.meses('2024-11', 12, 500)
        self.assertEqual(s(dejo)['segmento'], 'EN_RIESGO')
        self.assertIn('2025-10', s(dejo)['motivo'])
        sin_recientes = dict(self.meses('2025-11', 8, 500))                       # compró hasta 2026-06
        self.assertEqual(s(sin_recientes)['segmento'], 'EN_RIESGO')
        cae = dict(self.meses('2024-11', 12, 1000), **self.meses('2025-11', 12, 500))
        r = s(cae)
        self.assertEqual((r['segmento'], r['variacion_12m']), ('EN_RIESGO', D('-0.5')))
        nuevo = self.meses('2026-01', 10, 400)                                    # sin año anterior: no "cae"
        self.assertEqual(s(nuevo)['segmento'], 'CONSOLIDADO')
        # El mes en curso (2026-11) no cuenta: está incompleto.
        self.assertEqual(s({'2026-11': D(5000)})['segmento'], 'SIN_COMPRAS')

    def test_tablero_totales_filtros_y_participacion(self):
        dist = [dict(codigo='1', nombre='A', ciudad='Tarija', asesor='Victor', sucursal='TARIJA', observacion=None),
                dict(codigo='2', nombre='B', ciudad='Santa Cruz', asesor='Richard', sucursal='TARIJA', observacion=None),
                dict(codigo='3', nombre='C', ciudad='La Paz', asesor='Carolina', sucursal='LA PAZ', observacion=None)]

        def fila(cliente, mes, ventas, margen, almacen_='05494', sin_costo=0, linea='398'):
            return dict(mes=mes, codigo_cliente=cliente, almacen=almacen_, linea_id=linea, linea_nombre='LEO',
                        vendedor='7', ventas=D(ventas), margen=D(margen), ventas_sin_costo=D(sin_costo), renglones=1)
        filas = [fila('1', '2026-03', 1000, 300), fila('1', '2025-03', 500, 100),
                 fila('2', '2026-04', 600, 100, sin_costo=100), fila('3', '2026-03', 400, 80, '05406'),
                 fila('3', '2026-05', 200, 40, '05494'),                     # La Paz comprando en Tarija
                 fila('9', '2026-03', 9999, 1)]                               # no está en cartera
        totales = {('2026-03', '05494'): D(5000), ('2026-04', '05494'): D(3000), ('2026-03', '05406'): D(2000)}
        t = dist_tablero.construir(filas, totales, dist, '2026-01', '2026-11', '2026-11')
        i = t['indicadores']
        self.assertEqual((i['ventas'], i['margen'], i['ventas_anterior']), (D(2200), D(520), D(500)))
        self.assertEqual(i['variacion_anual'], D('3.4'))
        self.assertEqual(i['margen_pct'], D(520) / D(2100))                   # sobre ventas con costo
        self.assertEqual(i['participacion'], D(2200) / D(10000))
        self.assertEqual((i['distribuidores'], i['con_compra'], i['fuera_de_sucursal']), (3, 3, D(200)))
        self.assertEqual([(g['nombre'], g['ventas']) for g in t['por_sucursal']], [('TARIJA', D(1600)), ('LA PAZ', D(600))])
        self.assertEqual([g['nombre'] for g in t['por_ciudad']], ['Tarija', 'La Paz', 'Santa Cruz'])   # empate en 600: orden alfabético
        self.assertEqual(t['periodo']['mes_en_curso'], '2026-11')
        self.assertEqual(len(t['serie']), 24)
        self.assertEqual(sum(s['distribuidores'] for s in t['segmentos']), 3)

        tarija = dist_tablero.construir(filas, totales, dist, '2026-01', '2026-11', '2026-11', sucursal='TARIJA')
        self.assertEqual(tarija['indicadores']['ventas'], D(1600))
        self.assertEqual(tarija['indicadores']['participacion'], D(1600) / D(8000))
        victor = dist_tablero.construir(filas, totales, dist, '2026-01', '2026-11', '2026-11', asesor='Victor')
        self.assertEqual((victor['indicadores']['ventas'], victor['indicadores']['participacion']), (D(1000), None))
        # El segmento no cambia al filtrar.
        seg = lambda tablero, c: next(r['segmento'] for r in tablero['distribuidores'] if r['codigo'] == c)
        self.assertEqual(seg(t, '1'), seg(victor, '1'))
        with self.assertRaises(ValueError):
            dist_tablero.construir(filas, totales, dist, '2026-05', '2026-01', '2026-11')

    def test_ficha(self):
        filas = [dict(mes='2026-03', codigo_cliente='1', almacen='05494', linea_id='398', linea_nombre='LEO', vendedor='7',
                      ventas=D(1000), margen=D(300), ventas_sin_costo=D(0), renglones=1),
                 dict(mes='2026-04', codigo_cliente='1', almacen='05406', linea_id='58', linea_nombre='VULCANO', vendedor='9',
                      ventas=D(500), margen=D(100), ventas_sin_costo=D(0), renglones=1)]
        f = dist_tablero.detalle(filas, dict(codigo='1'), '2026-01', '2026-11', '2026-11', {'7': 'VICTOR ARANDA'})
        self.assertEqual([v['nombre'] for v in f['vendedores']], ['VICTOR ARANDA', 'Vendedor 9'])
        self.assertEqual([s['nombre'] for s in f['sucursales']], ['TARIJA', 'LA PAZ'])
        self.assertEqual(f['lineas'][0]['participacion'], D(1000) / D(1500))


class ApiTest(Base):
    def cabecera(self, rol):
        ahora = datetime.now(timezone.utc)
        return {'Authorization': 'Bearer ' + jwt.encode(
            {'sub': 'u', 'rol': rol, 'iat': ahora, 'exp': ahora + timedelta(hours=1)},
            config.JWT_SECRET or os.environ['JWT_SECRET'], algorithm='HS256')}

    def setUp(self):
        super().setUp()
        parche = patch.object(config, 'JWT_SECRET', os.environ['JWT_SECRET'])
        parche.start()
        self.addCleanup(parche.stop)
        self.cliente = TestClient(main.app)

    def test_permisos(self):
        tablero = '/api/analitica/distribuidores/tablero'
        self.assertEqual(self.cliente.get(tablero, headers=self.cabecera('GERENCIA')).status_code, 200)
        self.assertEqual(self.cliente.get(tablero, headers=self.cabecera('ADMIN')).status_code, 200)
        self.assertEqual(self.cliente.get(tablero, headers=self.cabecera('VENTAS')).status_code, 403)
        self.assertEqual(self.cliente.get(tablero + '/1603', headers=self.cabecera('GERENCIA')).status_code, 200)
        self.assertEqual(self.cliente.get(tablero + '/0000', headers=self.cabecera('GERENCIA')).status_code, 404)
        for rol in ('GERENCIA', 'VENTAS'):
            self.assertEqual(self.cliente.get('/api/analitica/cartera', headers=self.cabecera(rol)).status_code, 403)
            self.assertEqual(self.cliente.post('/api/analitica/cartera/actualizar-datos',
                                               headers=self.cabecera(rol)).status_code, 403)
            self.assertEqual(self.cliente.put('/api/analitica/cartera/distribuidores/1603', headers=self.cabecera(rol),
                                              json=dict(nombre='x', ciudad='x', asesor_id=1)).status_code, 403)

    def test_tablero_y_cartera_de_punta_a_punta(self):
        erp = ErpFalso([venta(1603, datetime(2026, m, 5), 1000, costo=400) for m in range(1, 11)]
                       + [venta(23418, datetime(2026, 2, 5), 700, almacen_='05494', costo=300)])
        dist_resumen.reconstruir('admin', erp, date.today())
        r = self.cliente.get('/api/analitica/distribuidores/tablero?desde=2026-01&hasta=2026-10',
                             headers=self.cabecera('GERENCIA'))
        self.assertEqual(r.status_code, 200, r.text)
        t = r.json()
        self.assertEqual(t['indicadores']['ventas'], 10700)
        self.assertEqual(t['indicadores']['distribuidores'], 61)
        self.assertFalse(t['puede_administrar'])
        self.assertEqual(t['carga']['ultima_correcta']['estado'], 'OK')
        ficha = self.cliente.get('/api/analitica/distribuidores/tablero/1603?desde=2026-01&hasta=2026-10',
                                 headers=self.cabecera('GERENCIA')).json()
        self.assertEqual([v['nombre'] for v in ficha['vendedores']][:1], ['VICTOR ARANDA'])
        tecmains = next(d for d in t['distribuidores'] if d['codigo'] == '23418')
        self.assertEqual(tecmains['fuera_de_sucursal'], 700)        # La Paz comprando en Tarija
        self.assertEqual(self.cliente.get('/api/analitica/distribuidores/tablero?desde=2026-13',
                                          headers=self.cabecera('ADMIN')).status_code, 400)
        admin = self.cabecera('ADMIN')
        c = self.cliente.get('/api/analitica/cartera', headers=admin).json()
        self.assertEqual(len(c['distribuidores']), 61)
        martin = next(a for a in c['asesores'] if a['nombre'] == 'Martin')
        r = self.cliente.put('/api/analitica/cartera/distribuidores/1603', headers=admin,
                             json=dict(nombre='TRICON', ciudad='Sucre', asesor_id=martin['id'], observacion='prueba'))
        self.assertEqual(r.status_code, 200, r.text)
        r = self.cliente.post('/api/analitica/cartera/asesores', headers=admin, json=dict(nombre='Victor', sucursal='TARIJA'))
        self.assertEqual(r.status_code, 400)
        with patch('distributor_report.get_directory', lambda: {'77': dict(name='NUEVO', status='91001')}):
            con = self.cliente.get('/api/analitica/cartera/conciliacion', headers=admin).json()
        self.assertEqual(con['sin_clasificar'][0]['codigo'], '77')


if __name__ == '__main__':
    unittest.main()
