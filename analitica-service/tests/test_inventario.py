import unittest
from datetime import date, datetime
from decimal import Decimal as D

import inventario as inv

HOY = date(2026, 12, 21)
DESDE, HASTA = date(2025, 12, 21), date(2026, 12, 22)


def stock(producto, almacen='05494', unidades='10', costo='1000', linea=398,
          nombre='LEO', unitario='100', estado='05201', disponible=None, usd='100'):
    return dict(producto=producto, almacen=almacen, stock=D(unidades),
                disponible=D(disponible if disponible is not None else unidades),
                comprometido=D('0'), costo_unitario=D(unitario), costo_total=D(costo),
                costo_total_usd=None if usd is None else D(usd),
                linea=linea, linea_nombre=nombre, descripcion=f'Producto {producto}',
                codigo_fabrica='F-1', estado=estado)


def venta(producto, almacen='05494', unidades='120', costo='6000', linea=398, nombre='LEO',
          usd='600'):
    return dict(producto=producto, almacen=almacen, unidades=D(unidades),
                costo_vendido=D(costo), costo_vendido_usd=None if usd is None else D(usd),
                salidas=5, linea=linea, linea_nombre=nombre,
                descripcion=f'Producto {producto}')


def ultima(producto, fecha):
    return dict(producto=producto, ultima=fecha)


def ingreso(linea, documento, dia, costo='10000'):
    return dict(linea=linea, documento=documento, dia=dia, costo=D(costo))


class ClasificacionTest(unittest.TestCase):
    def test_el_documento_de_ingreso_dice_si_la_linea_es_importada(self):
        lineas = inv.clasificar_lineas([
            ingreso(58, '04301', '20250110'), ingreso(58, '04301', '20250820'),
            ingreso(45, '04601', '20250105'), ingreso(45, '04601', '20250115'),
            ingreso(6, '04301', '20250101', '5000'), ingreso(6, '04601', '20250601', '5000'),
        ])
        self.assertEqual(lineas['58']['origen'], 'Importación')
        self.assertEqual(lineas['45']['origen'], 'Nacional')
        self.assertEqual(lineas['6']['origen'], 'Mixta')

    def test_el_intervalo_es_el_promedio_entre_reposiciones(self):
        lineas = inv.clasificar_lineas([
            ingreso(58, '04301', '20250101'), ingreso(58, '04301', '20250301'),
            ingreso(58, '04301', '20250501'),
        ])
        self.assertEqual(lineas['58']['reposiciones'], 3)
        self.assertEqual(lineas['58']['intervalo_dias'], 60)   # 120 días / 2 intervalos

    def test_con_un_solo_ingreso_no_hay_intervalo_que_medir(self):
        lineas = inv.clasificar_lineas([ingreso(53, '04301', '20250101')])
        self.assertIsNone(lineas['53']['intervalo_dias'])
        cobertura, medida = inv.cobertura_de('53', lineas, D('1'), inv.COBERTURA_POR_ORIGEN)
        self.assertFalse(medida)
        self.assertEqual(cobertura, D(inv.COBERTURA_POR_ORIGEN['Importación']))

    def test_el_factor_multiplica_la_cobertura_medida(self):
        lineas = inv.clasificar_lineas([
            ingreso(58, '04301', '20250101'), ingreso(58, '04301', '20250131')])
        cobertura, medida = inv.cobertura_de('58', lineas, D('2'), inv.COBERTURA_POR_ORIGEN)
        self.assertTrue(medida)
        self.assertEqual(cobertura, D(60))

    def test_las_lineas_45_y_441_son_una_sola(self):
        lineas = inv.clasificar_lineas([ingreso(45, '04601', '20250101'),
                                        ingreso(441, '04601', '20250201')])
        self.assertEqual(sorted(lineas), ['45'])
        self.assertEqual(lineas['45']['nombre'], 'STIHL')


class TableroTest(unittest.TestCase):
    def armar(self, filas_stock, filas_venta=(), ultimas=(), lineas=None, **kw):
        return inv.armar(filas_stock, filas_venta, ultimas, lineas or {}, HOY, DESDE, HASTA, **kw)

    def test_el_showroom_suma_al_capital_pero_no_a_la_rotacion(self):
        datos = self.armar([stock(1, '05494', costo='1000'), stock(2, '05495', costo='400')],
                           [venta(1, '05494', costo='3650')])
        self.assertEqual(datos['total']['costo'], D('1400'))
        self.assertEqual(datos['total']['costo_en_venta'], D('1000'))
        self.assertEqual(datos['total']['costo_en_exhibicion'], D('400'))
        linea = datos['lineas'][0]
        # Los días se calculan solo con el stock que puede venderse.
        self.assertEqual(linea['costo_en_venta'], D('1000'))
        self.assertEqual(linea['costo_en_exhibicion'], D('400'))
        self.assertEqual(round(linea['dias_inventario']), 100)   # 1000 / (3650/366)

    def test_una_linea_sin_ventas_no_tiene_dias_de_inventario(self):
        datos = self.armar([stock(1)])
        self.assertIsNone(datos['lineas'][0]['dias_inventario'])
        self.assertIsNone(datos['lineas'][0]['rotaciones_ano'])

    def test_los_almacenes_fuera_del_tablero_se_ignoran(self):
        datos = self.armar([stock(1, '05494', costo='1000'), stock(2, '05401', costo='9999'),
                            stock(3, '05408', costo='8888'), stock(4, '05414', costo='7777')])
        self.assertEqual(datos['total']['costo'], D('1000'))
        self.assertEqual([a['codigo'] for a in datos['almacenes']], ['05494'])

    def test_la_antiguedad_separa_el_nunca_vendido(self):
        datos = self.armar(
            [stock(1, costo='100'), stock(2, costo='200'), stock(3, costo='300')],
            ultimas=[ultima(1, datetime(2026, 12, 1)), ultima(2, datetime(2024, 1, 1))])
        tramos = {t['nombre']: t for t in datos['antiguedad']}
        self.assertEqual(tramos['Hasta 90 días']['costo'], D('100'))
        self.assertEqual(tramos['Más de un año']['costo'], D('200'))
        self.assertEqual(tramos['Nunca se vendió']['costo'], D('300'))
        self.assertEqual(tramos['Nunca se vendió']['productos'], 1)

    def test_el_menor_movimiento_ordena_por_venta_y_luego_por_plata(self):
        datos = self.armar(
            [stock(1, costo='100'), stock(2, costo='900'), stock(3, costo='500')],
            [venta(1, unidades='50', costo='10')], cuantos_lentos=2)
        grupo = datos['lentos'][0]
        # Los dos sin ventas primero, el caro antes que el barato.
        self.assertEqual([p['producto'] for p in grupo['productos']], ['2', '3'])
        self.assertEqual(grupo['productos'][0]['costo'], D('900'))

    def test_un_producto_sin_linea_se_agrupa_aparte(self):
        datos = self.armar([dict(stock(1), linea=None, linea_nombre=None)])
        self.assertEqual(datos['lineas'][0]['id'], 'SIN_LINEA')
        self.assertEqual(datos['lineas'][0]['nombre'], 'Sin catálogo')

    def test_un_renglon_sin_costo_se_informa_y_no_detiene_el_tablero(self):
        datos = self.armar([dict(stock(1), costo_total=None), stock(2, costo='300')])
        self.assertEqual(datos['total']['costo'], D('300'))
        self.assertEqual(len(datos['incidencias']), 1)

    def test_el_quiebre_entra_en_la_reposicion_con_disponible_cero(self):
        lineas = inv.clasificar_lineas([ingreso(398, '04601', '20250101'),
                                        ingreso(398, '04601', '20250201')])   # intervalo 31
        datos = self.armar([], [venta(7, unidades='366', costo='3660')], lineas=lineas)
        self.assertEqual(datos['quiebres_total'], 1)
        falta = datos['reposicion'][0]
        self.assertEqual(falta['producto'], '7')
        self.assertTrue(falta['quiebre'])
        self.assertEqual(falta['disponible'], D('0'))
        self.assertEqual(falta['demanda_diaria'], D('1'))        # 366 unidades / 366 días
        self.assertEqual(falta['faltan'], D('31'))               # un intervalo de cobertura
        self.assertEqual(falta['costo_reposicion'], D('310'))    # costo unitario del kardex

    def test_lo_que_ya_tiene_cobertura_no_entra_en_la_reposicion(self):
        lineas = inv.clasificar_lineas([ingreso(398, '04601', '20250101'),
                                        ingreso(398, '04601', '20250201')])
        datos = self.armar([stock(7, unidades='1000', costo='100000')],
                           [venta(7, unidades='366', costo='3660')], lineas=lineas)
        self.assertEqual(datos['reposicion'], [])

    def test_el_stock_del_showroom_siempre_es_excedente_para_trasladar(self):
        lineas = inv.clasificar_lineas([ingreso(398, '04601', '20250101'),
                                        ingreso(398, '04601', '20250201')])
        datos = self.armar(
            [stock(7, '05495', unidades='40', costo='4000'),
             stock(7, '05405', unidades='1', costo='100')],
            [venta(7, '05405', unidades='366', costo='3660')], lineas=lineas)
        traslado = datos['traslados'][0]
        self.assertEqual(traslado['producto'], '7')
        self.assertEqual(traslado['desde'], ['05495'])
        self.assertEqual(traslado['hacia'], ['05405'])
        self.assertEqual(traslado['unidades'], D('30'))   # faltan 31 y hay 1 disponible

    def test_sin_faltante_en_ningun_almacen_no_se_propone_traslado(self):
        datos = self.armar([stock(7, '05495', unidades='40', costo='4000')])
        self.assertEqual(datos['traslados'], [])


class ValorizacionTest(unittest.TestCase):
    """Costo histórico contra costo de reposición."""

    def armar(self, filas_stock, filas_venta=(), **kw):
        return inv.armar(filas_stock, filas_venta, (), {}, HOY, DESDE, HASTA, **kw)

    def test_sin_tipo_de_cambio_no_se_valoriza_nada(self):
        datos = self.armar([stock(1)])
        self.assertIsNone(datos['valorizacion'])
        self.assertIsNone(datos['lineas'][0]['costo_reposicion'])

    def test_la_brecha_es_el_costo_en_dolares_al_cambio_de_hoy(self):
        # Entró a 6,96 y hoy el dólar está a 12,10.
        datos = self.armar([stock(1, costo='696', usd='100')], tipo_cambio=D('12.1'))
        v = datos['valorizacion']
        self.assertEqual(v['costo_historico'], D('696'))
        self.assertEqual(v['costo_usd'], D('100'))
        self.assertEqual(v['costo_reposicion'], D('1210.0'))
        self.assertEqual(v['brecha'], D('514.0'))
        self.assertEqual(v['tipo_implicito'], D('6.96'))
        self.assertAlmostEqual(float(v['brecha_relativa']), 514 / 696, places=6)

    def test_el_resultado_por_tenencia_sale_de_lo_vendido(self):
        datos = self.armar([stock(1, costo='696', usd='100')],
                           [venta(1, costo='1392', usd='200')], tipo_cambio=D('12.1'))
        v = datos['valorizacion']
        self.assertEqual(v['vendido_historico'], D('1392'))
        self.assertEqual(v['vendido_reposicion'], D('2420.0'))
        self.assertEqual(v['tenencia_realizada'], D('1028.0'))
        self.assertEqual(v['tipo_implicito_vendido'], D('6.96'))

    def test_un_renglon_sin_costo_en_dolares_no_se_valoriza_y_se_informa(self):
        datos = self.armar([stock(1, costo='696', usd='100'), stock(2, costo='500', usd=None)],
                           tipo_cambio=D('12.1'))
        v = datos['valorizacion']
        self.assertEqual(v['costo_historico'], D('1196'))   # el histórico sí los incluye a los dos
        self.assertEqual(v['costo_usd'], D('100'))          # la reposición solo al que tiene dólares
        self.assertEqual(v['sin_costo_usd'], D('500'))

    def test_cada_linea_lleva_su_tipo_de_cambio_implicito(self):
        datos = self.armar([stock(1, costo='696', usd='100', linea=398, nombre='LEO'),
                            stock(2, costo='1041', usd='100', linea=58, nombre='VULCANO')],
                           tipo_cambio=D('12.1'))
        por_linea = {l['nombre']: l for l in datos['lineas']}
        self.assertEqual(por_linea['LEO']['tipo_implicito'], D('6.96'))
        self.assertEqual(por_linea['VULCANO']['tipo_implicito'], D('10.41'))
        self.assertEqual(por_linea['LEO']['brecha'], D('514.0'))

    def test_el_costo_historico_no_se_modifica_al_valorizar(self):
        sin_tc = self.armar([stock(1, costo='696', usd='100')])
        con_tc = self.armar([stock(1, costo='696', usd='100')], tipo_cambio=D('12.1'))
        self.assertEqual(sin_tc['total']['costo'], con_tc['total']['costo'])
        self.assertEqual(sin_tc['lineas'][0]['costo'], con_tc['lineas'][0]['costo'])


class PeriodoTest(unittest.TestCase):
    def test_el_periodo_retrocede_meses_e_incluye_hoy(self):
        self.assertEqual(inv._periodo(12, HOY), (date(2025, 12, 21), date(2026, 12, 22)))
        self.assertEqual(inv._periodo(1, date(2026, 1, 15)), (date(2025, 12, 15), date(2026, 1, 16)))

    def test_el_dia_29_al_31_no_rompe_el_mes_anterior(self):
        self.assertEqual(inv._periodo(1, date(2026, 3, 31))[0], date(2026, 2, 28))


class ConsultasTest(unittest.TestCase):
    """Con una conexión simulada: comprueba el contrato, no el motor."""

    class Conexion:
        def __init__(self, responder):
            self.responder, self.consultas, self.cerrada = responder, [], False

        def cursor(self):
            return self

        def execute(self, sql, *parametros):
            self.consultas.append((sql, parametros))
            columnas, filas = self.responder(sql, parametros)
            self.description = [(c,) for c in columnas]
            self._filas = filas

        def fetchall(self):
            return self._filas

        def close(self):
            self.cerrada = True

    def test_solo_lectura_y_cierra_la_conexion(self):
        def responder(sql, parametros):
            if 'vtdevpro' in sql:
                return [], []
            return [], []
        conexion = self.Conexion(responder)
        datos = inv.obtener(meses=12, hoy=HOY, connection_factory=lambda: conexion)
        self.assertTrue(conexion.cerrada)
        self.assertTrue(all(s.lstrip().upper().startswith('SELECT') for s, _ in conexion.consultas))
        self.assertEqual(datos['total']['costo'], D('0'))
        self.assertEqual(datos['parametros']['meses'], 12)

    def test_la_consignacion_convierte_los_precios_en_dolares(self):
        columnas = ['producto', 'almacen', 'stock', 'costo_unitario', 'costo_total', 'linea',
                    'linea_nombre', 'descripcion', 'precio', 'moneda']
        filas = [(1, '05414', D('2'), D('100'), D('200'), 398, 'LEO', 'Bomba', D('50'), '90102'),
                 (2, '05414', D('1'), D('80'), D('80'), 398, 'LEO', 'Filtro', D('300'), '90101'),
                 (3, '05414', D('5'), D('10'), D('50'), 398, 'LEO', 'Tuerca', None, '90102')]
        conexion = self.Conexion(lambda sql, p: (columnas, filas))
        datos = inv.consignacion(tipo_cambio=D('12.1'), connection_factory=lambda: conexion)
        self.assertEqual(datos['total_costo'], D('330'))
        # 50 USD x 12,1 x 2 unidades = 1210, mas 300 Bs x 1 unidad.
        self.assertEqual(datos['total_precio'], D('1510.0'))
        self.assertEqual([p['producto'] for p in datos['sin_precio']], ['3'])
        self.assertIsNone(next(p for p in datos['productos'] if p['producto'] == '3')['precio'])

    def test_sin_permiso_sobre_los_tipos_de_cambio_el_tablero_igual_se_arma(self):
        def responder(sql, parametros):
            if 'cobtcamb' in sql:
                raise RuntimeError("Se denegó el permiso SELECT en el objeto 'cobtcamb'")
            return [], []
        conexion = self.Conexion(responder)
        datos = inv.obtener(meses=12, hoy=HOY, connection_factory=lambda: conexion)
        self.assertIsNone(datos['valorizacion'])
        self.assertIn('cobtcamb', datos['parametros']['aviso_tipo_cambio'])
        self.assertTrue(conexion.cerrada)

    def test_el_tipo_de_cambio_de_pantalla_evita_consultar_el_erp(self):
        def responder(sql, parametros):
            if 'cobtcamb' in sql:
                raise AssertionError('no debería consultarse')
            return [], []
        datos = inv.obtener(meses=12, hoy=HOY, tipo_cambio=D('12.1'),
                            connection_factory=lambda: self.Conexion(responder))
        self.assertEqual(datos['parametros']['tipo_cambio'], D('12.1'))
        self.assertEqual(datos['parametros']['tipo_cambio_fecha'], 'indicado en pantalla')

    def test_la_consignacion_exige_tipo_de_cambio(self):
        conexion = self.Conexion(lambda sql, p: ([], []))
        with self.assertRaises(ValueError):
            inv.consignacion(tipo_cambio=D('0'), connection_factory=lambda: conexion)
        with self.assertRaises(ValueError):
            inv.consignacion(almacen='05494', connection_factory=lambda: conexion)

    def test_la_exactitud_no_netea_faltantes_con_sobrantes(self):
        def responder(sql, parametros):
            if 'TOP 15' in sql:
                return (['fecha', 'almacen', 'movimiento', 'ajustes', 'importe', 'glosa'],
                        [('2025-01-18', '05494', '05702', 1, D('1663151'), 'INV')])
            return (['almacen', 'anio', 'mes', 'sobrantes', 'faltantes', 'ajustes'],
                    [('05494', 2025, 1, D('500'), D('1663151'), 1),
                     ('05405', 2026, 3, D('100'), D('0'), 2)])
        conexion = self.Conexion(responder)
        datos = inv.exactitud(meses=24, hoy=HOY, connection_factory=lambda: conexion)
        self.assertEqual(datos['total_faltantes'], D('1663151'))
        self.assertEqual(datos['total_sobrantes'], D('600'))
        self.assertEqual(datos['eventos'][0]['sentido'], 'Faltante')
        self.assertEqual(datos['eventos'][0]['almacen_nombre'], 'Depósito Central (Tarija)')


if __name__ == '__main__':
    unittest.main()
