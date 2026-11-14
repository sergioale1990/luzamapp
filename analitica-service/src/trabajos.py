"""Trabajos largos en segundo plano (Dataset IA). Estado en memoria: el
servicio debe ejecutarse con un solo proceso (ver Dockerfile)."""
from datetime import datetime, timedelta
from threading import Lock, Thread
from uuid import uuid4

_trabajos = {}
_lock = Lock()
CADUCIDAD = timedelta(hours=12)


def _limpiar():
    limite = datetime.now() - CADUCIDAD
    for clave in [k for k, t in _trabajos.items() if t['creado'] < limite and t['estado'] != 'en_curso']:
        archivo = _trabajos.pop(clave).get('archivo')
        if archivo and archivo.exists():
            archivo.unlink()


def iniciar(usuario, nombre_descarga, archivo, funcion):
    """funcion(progreso) -> mensaje final. Solo un trabajo a la vez."""
    with _lock:
        _limpiar()
        if any(t['estado'] == 'en_curso' for t in _trabajos.values()):
            raise ValueError('Ya hay una extracción en curso. Espera a que termine.')
        clave = uuid4().hex
        trabajo = dict(id=clave, usuario=usuario, estado='en_curso', mensaje='En cola...',
                       creado=datetime.now(), archivo=archivo, nombre=nombre_descarga)
        _trabajos[clave] = trabajo

    def correr():
        try:
            mensaje = funcion(lambda texto: trabajo.update(mensaje=texto))
            trabajo.update(estado='terminado', mensaje=mensaje)
        except Exception as exc:  # el error se muestra al usuario tal cual lo redactó el módulo
            trabajo.update(estado='error', mensaje=str(exc))
    Thread(target=correr, daemon=True).start()
    return clave


def obtener(clave, usuario):
    trabajo = _trabajos.get(clave)
    if not trabajo or trabajo['usuario'] != usuario:
        return None
    return trabajo
