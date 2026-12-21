"""Valida el mismo JWT que emite catalogo-service (HMAC con JWT_SECRET, claim "rol")
y decide el acceso por módulo según config.PERMISOS."""
from fastapi import Header, HTTPException

import config


def _claims(authorization):
    import jwt
    if not config.JWT_SECRET:
        raise HTTPException(500, 'JWT_SECRET no está configurado en analitica-service.')
    if not authorization or not authorization.lower().startswith('bearer '):
        raise HTTPException(401, 'No autenticado o sesión expirada')
    try:
        return jwt.decode(authorization[7:].strip(), config.JWT_SECRET.encode('utf-8'),
                          algorithms=['HS256', 'HS384', 'HS512'], options={'require': ['exp', 'sub']})
    except jwt.PyJWTError:
        raise HTTPException(401, 'No autenticado o sesión expirada') from None


def _usuario(authorization):
    claims = _claims(authorization)
    rol = str(claims.get('rol') or '')
    return dict(usuario=claims['sub'], rol=rol, permisos=config.permisos_de(rol))


def requiere(modulo):
    """Dependencia de FastAPI: el rol del token debe tener acceso al módulo."""
    def dependencia(authorization: str = Header(default=None)):
        usuario = _usuario(authorization)
        if modulo not in usuario['permisos']:
            raise HTTPException(403, 'Tu usuario no tiene permiso para esta función.')
        return usuario
    return dependencia


def autenticado(authorization: str = Header(default=None)):
    """Cualquier usuario con acceso a al menos un módulo de este servicio."""
    usuario = _usuario(authorization)
    if not usuario['permisos']:
        raise HTTPException(403, 'Tu usuario no tiene permiso para esta función.')
    return usuario


gestion = requiere('gestion')
comparativos = requiere('comparativos')
distribuidores = requiere('distribuidores')
actualizaciones = requiere('actualizaciones')
cartera = requiere('cartera')
taller = requiere('taller')
inventario = requiere('inventario')
