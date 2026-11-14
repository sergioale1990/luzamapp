"""Actualizaciones masivas sobre el ERP desde Excel (precios, descripciones, costos).

Reemplaza a updaters.py de la aplicación de escritorio. Las sentencias UPDATE
son las mismas; lo nuevo es que cada operación tiene dos pasos:
  1. planificar(): solo SELECT. Muestra valor actual y valor nuevo por fila.
  2. aplicar(): repite la lectura, ejecuta los UPDATE en una única transacción
     y deja constancia en la bitácora (usuario, fecha, antes y después).
Si alguna fila del Excel es inválida no se aplica nada.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json

from config import DATA_DIR
from excel_utils import cell_value_as_string, read_rows_from_excel

COMPANY = '98101'
COST_WAREHOUSE = '05494'
PRICE_LISTS = (1, 2)
PRICE_CURRENCY = '90102'  # USD, igual que en la aplicación de escritorio
TIPOS = ('precios', 'descripciones', 'costos')
MAX_FILAS = 20000
BITACORA = DATA_DIR / 'bitacora_actualizaciones.jsonl'


def round_4(value):
    return Decimal(str(value)).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)


def _decimal(value, minimum_exclusive=None, minimum=None):
    if value is None or str(value).strip() == '':
        raise ValueError('valor vacío')
    if isinstance(value, bool):
        raise ValueError('valor no numérico')
    try:
        number = Decimal(str(value).strip().replace(',', '.'))
    except InvalidOperation:
        raise ValueError(f'valor no numérico: {value}') from None
    if not number.is_finite():
        raise ValueError('valor no finito')
    if minimum_exclusive is not None and number <= minimum_exclusive:
        raise ValueError(f'debe ser mayor que {minimum_exclusive}')
    if minimum is not None and number < minimum:
        raise ValueError(f'no puede ser menor que {minimum}')
    return number


def leer_filas(path, tipo):
    """Columna A: código interno. Columna B: precio, descripción o costo USD."""
    if tipo not in TIPOS:
        raise ValueError('Tipo de actualización desconocido.')
    filas, vistos = [], {}
    for numero, row in enumerate(read_rows_from_excel(path), 2):
        if len(row) < 2:
            continue
        codigo = cell_value_as_string(row[0])
        if not codigo:
            continue  # igual que antes: las filas sin código se ignoran
        fila = dict(fila=numero, codigo=codigo, estado='ok', detalle='', cambios=[])
        try:
            if tipo == 'descripciones':
                valor = cell_value_as_string(row[1])
                if not valor:
                    raise ValueError('descripción vacía')
            elif tipo == 'precios':
                valor = _decimal(row[1].value, minimum_exclusive=0)
            else:
                valor = _decimal(row[1].value, minimum=0)
            fila['valor'] = valor
        except ValueError as exc:
            fila.update(estado='error', detalle=f'Fila {numero}: {exc}')
        if codigo in vistos:
            fila.update(estado='error', detalle=f'Código repetido (también en la fila {vistos[codigo]})')
        vistos.setdefault(codigo, numero)
        filas.append(fila)
        if len(filas) > MAX_FILAS:
            raise ValueError(f'El archivo supera las {MAX_FILAS} filas; divídelo.')
    if not filas:
        raise ValueError('El Excel no tiene filas con código a partir de la fila 2.')
    return filas


def _planificar(cur, tipo, filas, tipo_cambio):
    for f in filas:
        if f['estado'] == 'error':
            continue
        codigo = f['codigo']
        if tipo == 'precios':
            cur.execute('SELECT vtdlnlis, vtdlprec, vtdlmone FROM vtdlipre '
                        'WHERE vtdlnlis IN (1, 2) AND vtdlnpro = ?', codigo)
            actuales = {int(r[0]): r for r in cur.fetchall()}
            for lista in PRICE_LISTS:
                if lista in actuales:
                    f['cambios'].append(dict(campo=f'Precio lista {lista}', lista=lista,
                                             anterior=actuales[lista][1], nuevo=f['valor'],
                                             moneda_anterior=str(actuales[lista][2]).strip()))
            faltan = [str(l) for l in PRICE_LISTS if l not in actuales]
            if not actuales:
                f.update(estado='no_encontrado', detalle='El producto no está en las listas 1 ni 2')
            elif faltan:
                f['detalle'] = 'No está en la lista ' + ', '.join(faltan)
        elif tipo == 'descripciones':
            cur.execute('SELECT ivprdesc FROM ivproduc WHERE ivprofic = ? AND ivprnpro = ?', COMPANY, codigo)
            row = cur.fetchone()
            if not row:
                f.update(estado='no_encontrado', detalle='Producto no encontrado')
            else:
                f['cambios'].append(dict(campo='Descripción', anterior=(row[0] or '').strip(), nuevo=f['valor']))
        else:
            cur.execute('SELECT ivapstto, ivapcuus, ivapcubs, ivapctus, ivapctbs FROM ivalmpro '
                        'WHERE ivapofic = ? AND ivapnpro = ? AND ivapalma = ?', COMPANY, codigo, COST_WAREHOUSE)
            row = cur.fetchone()
            if not row:
                f.update(estado='no_encontrado', detalle=f'Sin registro en el almacén {COST_WAREHOUSE}')
                continue
            stock = Decimal(str(row[0] or 0))
            costo_usd = f['valor']
            costo_bs = round_4(costo_usd * tipo_cambio)
            total_usd = round_4(stock * costo_usd)
            total_bs = round_4(total_usd * tipo_cambio)
            f['calculado'] = (costo_usd, costo_bs, total_usd, total_bs)
            f['detalle'] = f'Stock total {stock}'
            for campo, anterior, nuevo in [('Costo unitario USD', row[1], costo_usd), ('Costo unitario Bs', row[2], costo_bs),
                                           ('Costo total USD', row[3], total_usd), ('Costo total Bs', row[4], total_bs)]:
                f['cambios'].append(dict(campo=campo, anterior=anterior, nuevo=nuevo))
    return filas


def _resumen(tipo, filas, tipo_cambio, base):
    return dict(tipo=tipo, base=base, tipo_cambio=tipo_cambio,
                total=len(filas),
                listas=sum(1 for f in filas if f['estado'] == 'ok'),
                no_encontradas=sum(1 for f in filas if f['estado'] == 'no_encontrado'),
                con_error=sum(1 for f in filas if f['estado'] == 'error'),
                filas=[{k: v for k, v in f.items() if k != 'calculado'} for f in filas])


def _tipo_cambio(tipo, tipo_cambio):
    if tipo != 'costos':
        return None
    try:
        return _decimal(tipo_cambio, minimum_exclusive=0)
    except ValueError:
        raise ValueError('Indica el tipo de cambio (Bs por USD) para actualizar costos.') from None


def _conexion(connection_factory, escritura=False):
    """La vista previa usa el usuario de solo lectura; aplicar, el de escritura."""
    if connection_factory is None:
        import db
        connection_factory = db.get_write_connection if escritura else db.get_connection
    return connection_factory()


def _base():
    from db import database_name
    return database_name()


def planificar(tipo, path, tipo_cambio=None, connection_factory=None):
    filas = leer_filas(path, tipo)
    tc = _tipo_cambio(tipo, tipo_cambio)
    conn = _conexion(connection_factory)
    try:
        _planificar(conn.cursor(), tipo, filas, tc)
    finally:
        conn.close()  # sin commit: solo lectura
    return _resumen(tipo, filas, tc, _base())


def aplicar(tipo, path, usuario, tipo_cambio=None, archivo='', connection_factory=None):
    filas = leer_filas(path, tipo)
    tc = _tipo_cambio(tipo, tipo_cambio)
    conn = _conexion(connection_factory, escritura=True)
    try:
        conn.autocommit = False
        cur = conn.cursor()
        _planificar(cur, tipo, filas, tc)
        errores = [f for f in filas if f['estado'] == 'error']
        if errores:
            raise ValueError('No se aplicó ningún cambio: corrige el Excel. ' + '; '.join(
                f"{f['codigo']}: {f['detalle']}" for f in errores[:10]))
        afectadas = 0
        for f in filas:
            if f['estado'] != 'ok':
                continue
            if tipo == 'precios':
                for cambio in f['cambios']:
                    cur.execute('UPDATE vtdlipre SET vtdlprec = ?, vtdlmone = ? WHERE vtdlnlis = ? AND vtdlnpro = ?',
                                f['valor'], PRICE_CURRENCY, cambio['lista'], f['codigo'])
                    afectadas += max(cur.rowcount, 0)
            elif tipo == 'descripciones':
                cur.execute('UPDATE ivproduc SET ivprdesc = ? WHERE ivprofic = ? AND ivprnpro = ?',
                            f['valor'], COMPANY, f['codigo'])
                afectadas += max(cur.rowcount, 0)
            else:
                cur.execute('UPDATE ivalmpro SET ivapcuus = ?, ivapcubs = ?, ivapctus = ?, ivapctbs = ? '
                            'WHERE ivapofic = ? AND ivapnpro = ? AND ivapalma = ?',
                            *f['calculado'], COMPANY, f['codigo'], COST_WAREHOUSE)
                afectadas += max(cur.rowcount, 0)
        resultado = _resumen(tipo, filas, tc, _base())
        resultado.update(aplicado=True, registros_afectados=afectadas, usuario=usuario,
                         fecha=datetime.now().isoformat(timespec='seconds'), archivo=archivo)
        # La bitácora se escribe antes del commit: si no se puede dejar
        # constancia, tampoco se confirma el cambio en el ERP.
        registrar(resultado)
        try:
            conn.commit()
        except Exception:
            with BITACORA.open('a', encoding='utf-8') as f:
                f.write(json.dumps(dict(fecha=datetime.now().isoformat(timespec='seconds'), usuario=usuario,
                                        tipo=tipo, base=resultado['base'], archivo=archivo,
                                        nota='COMMIT FALLIDO: la entrada anterior NO se aplicó en el ERP'),
                                   ensure_ascii=False) + '\n')
            raise
        return resultado
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


def _json(value):
    if isinstance(value, Decimal):
        return str(value)
    return str(value)


def registrar(resultado):
    BITACORA.parent.mkdir(parents=True, exist_ok=True)
    entrada = {k: resultado[k] for k in ('fecha', 'usuario', 'tipo', 'base', 'archivo', 'tipo_cambio',
                                          'total', 'listas', 'no_encontradas', 'registros_afectados')}
    entrada['filas'] = [f for f in resultado['filas'] if f['estado'] == 'ok']
    with BITACORA.open('a', encoding='utf-8') as f:
        f.write(json.dumps(entrada, ensure_ascii=False, default=_json) + '\n')


def leer_bitacora(limite=50):
    if not BITACORA.exists():
        return []
    with BITACORA.open(encoding='utf-8') as f:
        lineas = f.readlines()[-limite:]
    entradas = []
    for linea in reversed(lineas):
        e = json.loads(linea)
        e['filas'] = len(e.get('filas', []))  # el detalle queda en el archivo
        entradas.append(e)
    return entradas
