"""API de gestión y reportes LUZAM (antes aplicación de escritorio v2.3).

Todas las rutas cuelgan de /api/analitica y exigen el token emitido por
catalogo-service. Los módulos de cálculo son los mismos de la versión de
escritorio; este archivo solo los expone por HTTP.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from threading import Lock
import logging
import re
import shutil
import tempfile
from uuid import uuid4

from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

import config
import trabajos
import seguridad

log = logging.getLogger('analitica')
config.preparar_directorios()

app = FastAPI(title='LUZAM analítica', docs_url=None, redoc_url=None, openapi_url=None)
api = APIRouter(prefix='/api/analitica')
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


# ---------- utilidades ----------

def limpio(valor):
    """Convierte Decimal y fechas a tipos JSON."""
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, dict):
        return {str(k): limpio(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [limpio(v) for v in valor]
    if isinstance(valor, str):
        return valor.strip()
    return valor


def fecha(texto, nombre):
    try:
        return date.fromisoformat(str(texto).strip())
    except ValueError:
        raise ValueError(f'{nombre}: usa el formato AAAA-MM-DD.') from None


def rango(desde, hasta):
    primero, ultimo = fecha(desde, 'Fecha inicial'), fecha(hasta, 'Fecha final')
    if primero > ultimo:
        raise ValueError('La fecha inicial es posterior a la final.')
    return primero.isoformat(), ultimo.isoformat()


def temporal(sufijo='.xlsx'):
    return config.EXPORT_DIR / f'tmp_{uuid4().hex}{sufijo}'


def descarga(ruta, nombre):
    return FileResponse(ruta, media_type=XLSX, filename=nombre,
                        background=BackgroundTask(lambda: Path(ruta).unlink(missing_ok=True)))


def exportar(nombre, escribir):
    """escribir(ruta) genera el Excel; se borra después de enviarlo."""
    ruta = temporal()
    try:
        escribir(str(ruta))
    except Exception:
        ruta.unlink(missing_ok=True)
        raise
    return descarga(ruta, nombre)


@app.exception_handler(ValueError)
async def error_validacion(request: Request, exc: ValueError):
    return JSONResponse({'detail': str(exc)}, status_code=400)


@app.exception_handler(Exception)
async def error_general(request: Request, exc: Exception):
    log.exception('Error en %s', request.url.path)
    if type(exc).__module__.startswith('pyodbc'):
        return JSONResponse({'detail': 'No se pudo consultar el ERP (SQL Server). Revisa la conexión '
                                       f'en Configuración. Detalle: {exc}'}, status_code=502)
    return JSONResponse({'detail': f'Error interno: {exc}'}, status_code=500)


# ---------- sistema ----------

@api.get('/salud')
def salud():
    return {'estado': 'ok'}


@api.get('/sistema')
def sistema(u=Depends(seguridad.autenticado)):
    from db import database_name
    from sales_comparison import WAREHOUSES
    return dict(base=database_name(), empresa='98101', almacenes=WAREHOUSES,
                escritura_habilitada=config.PERMITIR_ESCRITURA_ERP,
                rol=u['rol'], permisos=u['permisos'])


@api.get('/sistema/conexion')
def probar_conexion(u=Depends(seguridad.gestion)):
    from db import get_connection
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute('SELECT DB_NAME()')
        return {'mensaje': 'Conexión correcta a ' + str(cur.fetchone()[0])}
    finally:
        conn.close()


# ---------- reportes de ventas ----------

@api.get('/reportes/linea')
def reporte_linea(linea: str, desde: str, formato: str = 'json', u=Depends(seguridad.gestion)):
    from reports import get_report_by_line_and_date
    from excel_utils import export_sales_report
    linea = linea.strip()
    if not linea:
        raise ValueError('Indica el código de línea.')
    inicio = fecha(desde, 'Fecha inicial').isoformat()
    filas = get_report_by_line_and_date(linea, inicio)
    if formato == 'xlsx':
        return exportar(f'reporte_linea_{linea}.xlsx', lambda ruta: export_sales_report(filas, ruta))
    return limpio(dict(linea=linea, desde=inicio, filas=filas))


@api.get('/reportes/detalle-ventas')
def detalle_ventas(desde: str, hasta: str, u=Depends(seguridad.gestion)):
    from reports import get_sales_detail_report
    from excel_utils import export_sales_detail
    inicio, fin = rango(desde, hasta)
    filas = get_sales_detail_report(inicio, fin)
    return exportar(f'detalle_ventas_{inicio}_{fin}.xlsx', lambda ruta: export_sales_detail(filas, ruta))


# ---------- análisis histórico por producto ----------

@api.get('/productos/buscar')
def buscar_productos(q: str, u=Depends(seguridad.gestion)):
    from product_report import search_products
    if len(q.strip()) < 2:
        raise ValueError('Escribe al menos 2 caracteres.')
    return limpio(search_products(q, 50))


@api.get('/productos/{codigo}/analisis')
def analisis_producto(codigo: str, desde: str, hasta: str, formato: str = 'json', u=Depends(seguridad.gestion)):
    from product_report import product_analysis
    from product_excel import export_product_analysis
    if not re.fullmatch(r'[0-9]{1,10}', codigo.strip()):
        raise ValueError('El código interno debe ser numérico.')
    inicio, fin = rango(desde, hasta)
    datos = product_analysis(codigo, inicio, fin)
    if formato == 'xlsx':
        return exportar(f'historico_producto_{codigo.strip()}.xlsx',
                        lambda ruta: export_product_analysis(datos, inicio, fin, ruta))
    return limpio(dict(datos, desde=inicio, hasta=fin, registros=len(datos['ventas'])))


# ---------- comparativos de gestiones ----------

class Periodo(BaseModel):
    year: str
    start: str
    end: str
    rate: str
    enabled: bool = True


class Comparativo(BaseModel):
    warehouse: str
    periods: list[Periodo]


class Origen(BaseModel):
    origin: str


_cache_comparativos = {}
_cache_lock = Lock()


def _firma(periodos, almacen):
    return almacen, tuple((p['year'], p['start'], p['end'], str(p['rate'])) for p in periodos)


def _comparativo(cuerpo, usar_cache):
    """La exportación reutiliza la consulta que el usuario previsualizó."""
    from sales_comparison import fetch_comparison, validate_periods
    activos = [p.model_dump() for p in cuerpo.periods if p.enabled]
    periodos = validate_periods(activos)
    firma = _firma(periodos, cuerpo.warehouse)
    with _cache_lock:
        guardado = _cache_comparativos.get(firma)
    if usar_cache and guardado and datetime.now() - guardado[0] < timedelta(minutes=30):
        return guardado[1]
    datos = fetch_comparison(activos, cuerpo.warehouse)
    with _cache_lock:
        _cache_comparativos[firma] = (datetime.now(), datos)
        while len(_cache_comparativos) > 4:
            _cache_comparativos.pop(min(_cache_comparativos, key=lambda k: _cache_comparativos[k][0]))
    return datos


@api.get('/comparativos/config')
def comparativos_config(u=Depends(seguridad.comparativos)):
    from sales_comparison import WAREHOUSES, load_settings
    ajustes = load_settings()
    return limpio(dict(almacenes=WAREHOUSES, warehouse=ajustes.get('warehouse', '05494'),
                       periods=ajustes.get('periods', []), origins=ajustes.get('origins', {})))


@api.post('/comparativos/consultar')
def comparativos_consultar(cuerpo: Comparativo, u=Depends(seguridad.comparativos)):
    from sales_comparison import ZERO, growth, save_settings, top_lines
    from comparison_store import load_origins
    datos = _comparativo(cuerpo, usar_cache=False)
    try:
        save_settings(dict(warehouse=cuerpo.warehouse, periods=[p.model_dump() for p in cuerpo.periods]))
    except OSError:
        log.warning('No se pudo guardar la configuración de comparativos', exc_info=True)
    origenes = load_origins()
    periodos = datos['periods']
    anterior = periodos[-2]
    rankings, lineas = [], {}
    for indice, p in enumerate(periodos[-2:]):
        filas = []
        for puesto, linea in enumerate(top_lines(p), 1):
            cambio = growth(linea['margin'], anterior['lines'].get(linea['id'], {}).get('margin', ZERO)) if indice else None
            filas.append(dict(puesto=puesto, id=linea['id'], name=linea['name'], margin=linea['margin'],
                              sales=linea['sales'], growth=cambio))
            lineas[linea['id']] = linea['name']
        rankings.append(dict(year=p['year'], lines=filas))
    return limpio(dict(
        warehouse=datos['warehouse'],
        periods=[dict(year=p['year'], start=p['start'], end=p['end'], rate=p['rate'], sales=p['sales'],
                      margin=p['margin'], count=p['count'], sales_usd=p['sales'] / p['rate'],
                      margin_usd=p['margin'] / p['rate'], sales_without_cost=p['sales_without_cost'],
                      returns=p['returns'], issues=p['issues']) for p in periodos],
        rankings=rankings,
        lineas=[dict(id=k, name=v, origin=origenes.get(k, 'Sin clasificar'))
                for k, v in sorted(lineas.items(), key=lambda par: par[1])],
        sin_ventas=[p['year'] for p in periodos if not p['count']]))


@api.put('/comparativos/origenes/{linea}')
def comparativos_origen(linea: str, cuerpo: Origen, u=Depends(seguridad.comparativos)):
    from comparison_store import ORIGINS, set_origin
    if cuerpo.origin not in ORIGINS + ('Sin clasificar',):
        raise ValueError('Origen inválido.')
    set_origin(linea, cuerpo.origin)
    return {'mensaje': 'Clasificación guardada.'}


@api.post('/comparativos/exportar')
def comparativos_exportar(cuerpo: Comparativo, u=Depends(seguridad.comparativos)):
    from sales_comparison import export_comparison
    from comparison_store import load_origins
    datos = _comparativo(cuerpo, usar_cache=True)
    origenes = load_origins()
    return exportar(f'comparativo_ventas_{cuerpo.warehouse}.xlsx',
                    lambda ruta: export_comparison(datos, origenes, ruta))


# ---------- distribuidores ----------

@api.get('/distribuidores/padron')
def distribuidores_padron(formato: str = 'json', u=Depends(seguridad.distribuidores)):
    from distributor_report import current_database, export_report, get_directory
    datos = dict(directory=list(get_directory().values()), generated_at=datetime.now(),
                 database=current_database())
    if formato == 'xlsx':
        return exportar('lista_distribuidores.xlsx', lambda ruta: export_report(datos, ruta, True))
    return limpio(datos)


@api.get('/distribuidores/ventas')
def distribuidores_ventas(desde: str, hasta: str, almacen: str = 'TODOS', linea: str = '',
                          formato: str = 'json', u=Depends(seguridad.distribuidores)):
    from distributor_report import export_report, fetch_report
    inicio, fin = rango(desde, hasta)
    datos = fetch_report(inicio, fin, almacen.strip() or 'TODOS', linea.strip() or None)
    if formato == 'xlsx':
        return exportar(f'ventas_distribuidores_{inicio}_{fin}.xlsx', lambda ruta: export_report(datos, ruta))
    return limpio(datos)


# ---------- reporte del taller ----------

@api.get('/taller/sucursales')
def taller_sucursales(u=Depends(seguridad.taller)):
    import taller_report
    return taller_report.sucursales()


@api.get('/taller')
def taller(desde: str, hasta: str, sucursales: str = '', linea: str = '', formato: str = 'json',
           u=Depends(seguridad.taller)):
    """Ingresos, margen, produccion por tecnico y por linea del taller."""
    import taller_report
    import taller_excel
    elegidas = [s.strip() for s in sucursales.split(',') if s.strip()] or None
    datos = taller_report.obtener(*rango(desde, hasta), elegidas, linea.strip() or None)
    if formato == 'xlsx':
        inicio, fin = datos['desde'], datos['hasta']
        return exportar(f'taller_{inicio}_{fin}.xlsx', lambda ruta: taller_excel.exportar(datos, ruta))
    # En pantalla no hace falta el detalle renglon por renglon: ese va en el Excel.
    return limpio({k: v for k, v in datos.items() if k != 'detalle'})


@api.get('/taller/comparativo')
def taller_comparativo(desde_anterior: str, hasta_anterior: str, desde: str, hasta: str,
                       sucursales: str = '', formato: str = 'json', u=Depends(seguridad.taller)):
    """Compara dos periodos del taller por linea de repuesto, clase de trabajo y tecnico."""
    import taller_report
    import taller_excel
    elegidas = [s.strip() for s in sucursales.split(',') if s.strip()] or None
    datos = taller_report.comparar(rango(desde_anterior, hasta_anterior), rango(desde, hasta), elegidas)
    if formato == 'xlsx':
        a, b = datos['periodos']
        return exportar(f"taller_comparativo_{a['desde']}_{b['hasta']}.xlsx",
                        lambda ruta: taller_excel.exportar_comparativo(datos, ruta))
    return limpio(datos)


# ---------- tablero de inventario, rotacion y abastecimiento ----------

def _numero_positivo(valor, nombre, maximo=None):
    try:
        numero = Decimal(str(valor).strip().replace(',', '.'))
    except Exception:
        raise ValueError(f'Valor invalido para {nombre}.') from None
    if not numero.is_finite() or numero <= 0 or (maximo is not None and numero > maximo):
        raise ValueError(f'El {nombre} debe ser mayor que cero'
                         + (f' y como maximo {maximo}.' if maximo is not None else '.'))
    return numero


def _factor(valor):
    """Factor de seguridad de la cobertura: 1 = el intervalo medido, tal cual."""
    return _numero_positivo(valor, 'factor de cobertura', 5)


@api.get('/inventario')
def inventario_tablero(meses: int = 12, factor: str = '1', lentos: int = 10,
                       tipo_cambio: str = '', formato: str = 'json',
                       u=Depends(seguridad.inventario)):
    """Inventario al costo, rotacion por linea, menor movimiento, reposicion y traslados."""
    import inventario
    if not 1 <= int(lentos) <= 50:
        raise ValueError('La cantidad de productos por linea debe estar entre 1 y 50.')
    tc = _numero_positivo(tipo_cambio, 'tipo de cambio', 100) if tipo_cambio.strip() else None
    datos = inventario.obtener(meses=int(meses), factor=_factor(factor), cuantos_lentos=int(lentos),
                               tipo_cambio=tc)
    if formato == 'xlsx':
        import inventario_excel
        hoy = date.today().isoformat()
        return exportar(f'inventario_{hoy}.xlsx', lambda ruta: inventario_excel.exportar(datos, ruta))
    return limpio(datos)


@api.get('/inventario/consignacion')
def inventario_consignacion(almacen: str = '05414', lista: int = 2, tipo_cambio: str = '',
                            formato: str = 'json', u=Depends(seguridad.inventario)):
    """Mercaderia en consignacion, al costo y al precio de lista."""
    import inventario
    tc = _numero_positivo(tipo_cambio, 'tipo de cambio') if tipo_cambio.strip() else None
    datos = inventario.consignacion(almacen=almacen.strip(), lista=int(lista), tipo_cambio=tc)
    if formato == 'xlsx':
        import inventario_excel
        return exportar(f"consignacion_{datos['almacen']}.xlsx",
                        lambda ruta: inventario_excel.exportar_consignacion(datos, ruta))
    return limpio(datos)


@api.get('/inventario/exactitud')
def inventario_exactitud(meses: int = 24, u=Depends(seguridad.inventario)):
    """Diferencias de conteo fisico por mes y almacen, con los ajustes mas grandes."""
    import inventario
    return limpio(inventario.exactitud(meses=int(meses)))


# ---------- tablero de distribuidores (lee el resumen, no el ERP) ----------

class Asesor(BaseModel):
    nombre: str
    sucursal: str
    activo: bool = True


class DistribuidorCartera(BaseModel):
    codigo: str | None = None
    nombre: str
    ciudad: str
    asesor_id: int
    observacion: str | None = None
    activo: bool = True


def _mes_actual():
    hoy = date.today()
    return f'{hoy.year:04d}-{hoy.month:02d}'


def _base_proyecto():
    """Conexión a la base propia, con la cartera inicial cargada si estaba vacía."""
    import almacen
    import cartera
    conn = almacen.conexion()
    try:
        cartera.sembrar_si_vacia(conn)
    except Exception:
        conn.close()
        raise
    return conn


def _periodo(desde, hasta):
    import dist_tablero
    actual = _mes_actual()
    desde = dist_tablero.validar_mes(desde or f'{actual[:4]}-01', 'Mes inicial')
    hasta = dist_tablero.validar_mes(hasta or actual, 'Mes final')
    if hasta > actual:
        hasta = actual
    return desde, hasta, actual


@api.get('/distribuidores/tablero')
def distribuidores_tablero(desde: str = '', hasta: str = '', sucursal: str = '', asesor: str = '',
                           ciudad: str = '', u=Depends(seguridad.distribuidores)):
    import cartera
    import dist_resumen
    import dist_tablero
    desde, hasta, actual = _periodo(desde, hasta)
    conn = _base_proyecto()
    try:
        datos = dist_tablero.construir(
            dist_resumen.leer_resumen(conn), dist_resumen.leer_totales(conn),
            cartera.listar_distribuidores(conn, solo_activos=True), desde, hasta, actual,
            sucursal.strip().upper() or None, asesor.strip() or None, ciudad.strip() or None)
        datos['carga'] = dist_resumen.ultima_carga(conn)
    finally:
        conn.close()
    datos['puede_administrar'] = 'cartera' in u['permisos']
    return limpio(datos)


@api.get('/distribuidores/tablero/{codigo}')
def distribuidores_ficha(codigo: str, desde: str = '', hasta: str = '', u=Depends(seguridad.distribuidores)):
    import cartera
    import dist_resumen
    import dist_tablero
    desde, hasta, actual = _periodo(desde, hasta)
    conn = _base_proyecto()
    try:
        distribuidor = next((d for d in cartera.listar_distribuidores(conn) if d['codigo'] == codigo.strip()), None)
        if not distribuidor:
            raise HTTPException(404, 'Ese cliente no está en la cartera de distribuidores.')
        # Nombres del registro de personas del ERP; si algun codigo no esta
        # ahi, se usa el asesor que lo tenga configurado en la cartera.
        nombres = {a['codigo_vendedor']: a['nombre'] for a in cartera.listar_asesores(conn) if a['codigo_vendedor']}
        nombres.update(dist_resumen.leer_vendedores(conn))
        return limpio(dist_tablero.detalle(dist_resumen.leer_resumen(conn), distribuidor, desde, hasta, actual, nombres))
    finally:
        conn.close()


# ---------- cartera de distribuidores (solo administración) ----------

@api.get('/cartera')
def cartera_listar(u=Depends(seguridad.cartera)):
    import cartera
    import dist_resumen
    conn = _base_proyecto()
    try:
        return limpio(dict(sucursales=cartera.SUCURSALES, asesores=cartera.listar_asesores(conn),
                           distribuidores=cartera.listar_distribuidores(conn),
                           carga=dist_resumen.ultima_carga(conn)))
    finally:
        conn.close()


@api.get('/cartera/conciliacion')
def cartera_conciliacion(u=Depends(seguridad.cartera)):
    """Compara la cartera con los clientes que hoy tienen lista 2 en el ERP."""
    import cartera
    from distributor_report import get_directory
    padron = get_directory()
    conn = _base_proyecto()
    try:
        return limpio(cartera.conciliar(conn, padron))
    finally:
        conn.close()


@api.post('/cartera/asesores')
def cartera_crear_asesor(cuerpo: Asesor, u=Depends(seguridad.cartera)):
    return _guardar_asesor(cuerpo, None)


@api.put('/cartera/asesores/{asesor_id}')
def cartera_editar_asesor(asesor_id: int, cuerpo: Asesor, u=Depends(seguridad.cartera)):
    return _guardar_asesor(cuerpo, asesor_id)


def _guardar_asesor(cuerpo, asesor_id):
    import cartera
    conn = _base_proyecto()
    try:
        cartera.guardar_asesor(conn, cuerpo.model_dump(), asesor_id)
        return {'mensaje': 'Asesor guardado.'}
    finally:
        conn.close()


@api.post('/cartera/distribuidores')
def cartera_crear_distribuidor(cuerpo: DistribuidorCartera, u=Depends(seguridad.cartera)):
    return _guardar_distribuidor(cuerpo, u, None)


@api.put('/cartera/distribuidores/{codigo}')
def cartera_editar_distribuidor(codigo: str, cuerpo: DistribuidorCartera, u=Depends(seguridad.cartera)):
    return _guardar_distribuidor(cuerpo, u, codigo)


def _guardar_distribuidor(cuerpo, u, codigo):
    import cartera
    conn = _base_proyecto()
    try:
        guardado = cartera.guardar_distribuidor(conn, cuerpo.model_dump(), u['usuario'], codigo)
        return {'mensaje': f'Distribuidor {guardado} guardado. El tablero lo reflejará en la próxima actualización de datos.'}
    finally:
        conn.close()


@api.post('/cartera/actualizar-datos')
def cartera_actualizar_datos(u=Depends(seguridad.cartera)):
    import dist_resumen
    dist_resumen.reconstruir_en_segundo_plano(u['usuario'])
    return {'mensaje': 'Actualización iniciada. Lee las ventas del ERP y puede tardar unos minutos.'}


# ---------- dataset IA (segundo plano) ----------

class Dataset(BaseModel):
    codigos: str
    desde: str
    hasta: str


@api.post('/dataset-ia')
def dataset_iniciar(cuerpo: Dataset, u=Depends(seguridad.gestion)):
    from dataset_ia import export_dataset, parse_codes, validate_dates
    codigos = parse_codes(cuerpo.codigos)
    validate_dates(cuerpo.desde.strip(), cuerpo.hasta.strip())
    archivo = config.EXPORT_DIR / f'dataset_{uuid4().hex}.xlsx'

    def trabajo(progreso):
        mensaje = export_dataset(' '.join(codigos), cuerpo.desde.strip(), cuerpo.hasta.strip(),
                                 str(archivo), progress=progreso)
        # El módulo original informa la ruta local; en la web no aplica.
        return mensaje.replace(f'Dataset guardado en:\n{archivo}\n\n', 'Dataset listo para descargar.\n')
    clave = trabajos.iniciar(u['usuario'], 'dataset_ia_luzam.xlsx', archivo, trabajo)
    return {'id': clave, 'productos': len(codigos)}


@api.get('/trabajos/{clave}')
def trabajo_estado(clave: str, u=Depends(seguridad.gestion)):
    trabajo = trabajos.obtener(clave, u['usuario'])
    if not trabajo:
        raise HTTPException(404, 'Trabajo no encontrado o caducado.')
    return dict(id=clave, estado=trabajo['estado'], mensaje=trabajo['mensaje'])


@api.get('/trabajos/{clave}/archivo')
def trabajo_archivo(clave: str, u=Depends(seguridad.gestion)):
    trabajo = trabajos.obtener(clave, u['usuario'])
    if not trabajo or trabajo['estado'] != 'terminado' or not trabajo['archivo'].exists():
        raise HTTPException(404, 'El archivo no está disponible.')
    return FileResponse(trabajo['archivo'], media_type=XLSX, filename=trabajo['nombre'])


# ---------- actualizaciones masivas (escriben en el ERP) ----------

def _con_excel(archivo: UploadFile, funcion):
    if not (archivo.filename or '').lower().endswith('.xlsx'):
        raise ValueError('Sube un archivo Excel .xlsx.')
    ruta = temporal()
    try:
        with ruta.open('wb') as destino:
            shutil.copyfileobj(archivo.file, destino)
        return funcion(str(ruta))
    finally:
        ruta.unlink(missing_ok=True)


@api.post('/actualizaciones/{tipo}/vista-previa')
def actualizacion_previa(tipo: str, archivo: UploadFile = File(...), tipo_cambio: str = Form(default=''),
                         u=Depends(seguridad.actualizaciones)):
    import actualizaciones
    return limpio(_con_excel(archivo, lambda ruta: actualizaciones.planificar(tipo, ruta, tipo_cambio)))


@api.post('/actualizaciones/{tipo}/aplicar')
def actualizacion_aplicar(tipo: str, archivo: UploadFile = File(...), tipo_cambio: str = Form(default=''),
                          u=Depends(seguridad.actualizaciones)):
    import actualizaciones
    if not config.PERMITIR_ESCRITURA_ERP:
        raise HTTPException(403, 'Las actualizaciones sobre el ERP están deshabilitadas en este servidor '
                                 '(PERMITIR_ESCRITURA_ERP=no).')
    return limpio(_con_excel(archivo, lambda ruta: actualizaciones.aplicar(
        tipo, ruta, u['usuario'], tipo_cambio, archivo.filename)))


@api.get('/actualizaciones/bitacora')
def actualizacion_bitacora(u=Depends(seguridad.actualizaciones)):
    import actualizaciones
    return actualizaciones.leer_bitacora()


app.include_router(api)


@app.on_event('startup')
def _al_arrancar():
    import dist_resumen
    dist_resumen.programar_nocturna()
