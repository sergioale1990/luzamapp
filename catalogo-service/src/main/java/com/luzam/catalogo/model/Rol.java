package com.luzam.catalogo.model;

/**
 * Roles del sistema. Que puede ver cada uno:
 *   ADMIN    - todo (catalogo, gestion y reportes, actualizaciones, usuarios).
 *   VENTAS   - listas de precios y comparativos de gestiones.
 *   GERENCIA - listas de precios y reportes de distribuidores.
 * Las reglas se aplican en SecurityConfig (catalogo y reportes) y en
 * analitica-service (config.py). El frontend solo las refleja en el menu.
 */
public enum Rol {
    ADMIN,
    VENTAS,
    GERENCIA
}
