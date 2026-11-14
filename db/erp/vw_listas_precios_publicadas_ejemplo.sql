-- Vista de solo lectura sobre el sistema de gestion comercial (ERP).
-- Unica puerta de entrada de sync-service: el usuario de aplicacion
-- (catalogo_sync_ro) solo debe tener permiso SELECT sobre esta vista,
-- nunca sobre las tablas base.
--
-- Tablas y columnas confirmadas con el area comercial (julio 2026):
--   ivproduc  - productos: ivprnpro (codigo interno), ivprcfab (codigo de
--               fabrica), ivprdesc (descripcion), ivprline (codigo linea),
--               ivprgrup (codigo grupo), ivprsubg (codigo subgrupo),
--               ivprstat (estado: 05201 = vigente, 05202 = descontinuado)
--   ivlinpro  - lineas: ivlicodi (codigo), ivlidesc (descripcion)
--   ivgrupro  - grupos: ivgrcodi (codigo), ivgrdesc (descripcion).
--               Independiente de la linea (no es jerarquico).
--   ivsubpro  - subgrupos: ivsgcodi (codigo), ivsgdesc (descripcion).
--               Tambien independiente de la linea.
--   vtdlipre  - precios: vtdlnlis (numero de lista), vtdlnpro (codigo
--               interno del producto), vtdlmone (moneda), vtdlprec
--               (precio), vtdlcove (descuento, en porcentaje).
--               El precio es el mismo en lista 1 (publica) y lista 2
--               (distribuidor); lo unico que cambia es el descuento.
--               Este proyecto solo usa la lista 2 (distribuidor).
--
-- Nota sobre tipos: ivprnpro, ivprline, ivprgrup, ivprsubg y vtdlmone se
-- ven en las capturas como numeros sin cero a la izquierda (58, 398,
-- 1608...), a diferencia de ivprstat/ivprofic/ivprctab que sí lo tienen.
-- Eso sugiere que los primeros son columnas numericas (INT) y los
-- segundos char/varchar de ancho fijo. Por eso se castea explicitamente
-- a VARCHAR antes de RTRIM: funciona igual sea cual sea el tipo real,
-- sin depender de adivinar bien. Ajustar si al probar la vista SQL
-- Server devuelve un tipo distinto al esperado.
--
-- Lineas confirmadas para el arranque (codigo real de ivprline):
--   58  = Vulcano
--   398 = LEO
--   530 = IRCEM
--   538 = PORTEN
--   545 = HIDROTEK
-- (Stihl y Ballena quedan pendientes de confirmar; no estan en el
-- filtro de abajo todavia)
--
-- Fase 2 (stock): ivalmpro tiene una fila por producto y almacen.
-- ivapnpro = codigo de producto, ivapalma = codigo de almacen (se ve con
-- cero a la izquierda, ej. 05405 -> char/varchar de ancho fijo, igual que
-- ivprstat), ivapstdi = stock disponible (ya descuenta lo reservado; NO
-- usar ivapstto, que es el total sin descontar reservas). El area
-- comercial confirmo que solo estos 4 almacenes cuentan para disponibilidad
-- (la tabla trae otros codigos, 05401-05404, que no se usan):
--   05494 = Tarija
--   05406 = La Paz
--   05405 = Sucre
--   05495 = Showroom
-- Se suma el stock disponible de esos 4 almacenes; no se desglosa por
-- sucursal en esta fase.

-- Base de datos real del ERP confirmada: orixdbs2.
-- IMPORTANTE: pararse en esta base ANTES de correr el script. Si no se
-- cambia de base, SSMS crea la vista en la que tengas seleccionada en
-- ese momento (a algunos les paso que quedo en "master", y por eso
-- SSMS la mostraba dentro de "Vistas de sistema" en vez de en la
-- carpeta "Vistas" de orixdbs2).
-- La vista debe existir en la MISMA base que ERP_DB_NAME del archivo .env:
-- orixdbs (trabajo) u orixdbs2 (pruebas). Ejecutar este script en cada una
-- cambiando la linea siguiente.
USE orixdbs;
GO

-- Motor confirmado: SQL Server 2008 R2. Por eso NO se usa
-- "CREATE OR ALTER VIEW" (sintaxis de SQL Server 2016 en adelante,
-- 2008 R2 no la reconoce). En su lugar: borrar si ya existe y
-- crear de nuevo, que es compatible con cualquier version.
IF OBJECT_ID('dbo.vw_listas_precios_publicadas', 'V') IS NOT NULL
    DROP VIEW dbo.vw_listas_precios_publicadas;
GO

CREATE VIEW dbo.vw_listas_precios_publicadas AS
SELECT
    RTRIM(CAST(p.ivprnpro AS VARCHAR(30)))  AS codigo_producto,
    RTRIM(p.ivprcfab)                       AS codigo_fabrica,
    RTRIM(p.ivprdesc)                       AS descripcion,
    RTRIM(CAST(p.ivprline AS VARCHAR(30)))  AS codigo_linea,
    RTRIM(l.ivlidesc)                       AS nombre_linea,
    RTRIM(CAST(p.ivprgrup AS VARCHAR(30)))  AS codigo_grupo,
    RTRIM(g.ivgrdesc)                       AS nombre_grupo,
    RTRIM(CAST(p.ivprsubg AS VARCHAR(30)))  AS codigo_subgrupo,
    RTRIM(s.ivsgdesc)                       AS nombre_subgrupo,
    d.vtdlprec                              AS precio,
    d.vtdlcove                              AS descuento,
    RTRIM(CAST(d.vtdlmone AS VARCHAR(20)))  AS moneda,
    ISNULL(stk.stock_disponible, 0)         AS stock_disponible
FROM dbo.ivproduc p
JOIN dbo.ivlinpro l
    ON l.ivlicodi = p.ivprline
LEFT JOIN dbo.ivgrupro g
    ON g.ivgrcodi = p.ivprgrup
LEFT JOIN dbo.ivsubpro s
    ON s.ivsgcodi = p.ivprsubg
JOIN dbo.vtdlipre d
    ON d.vtdlnpro = p.ivprnpro
   AND d.vtdlnlis = 2 -- solo lista distribuidor
LEFT JOIN (
    -- Stock disponible sumado entre los 4 almacenes activos (ver nota
    -- arriba). ivapstdi viene con decimales (ej. 1.000000) pero el
    -- negocio maneja unidades enteras, por eso se redondea al convertir.
    SELECT ivapnpro, CAST(ROUND(SUM(ivapstdi), 0) AS INT) AS stock_disponible
    FROM dbo.ivalmpro
    WHERE ivapalma IN ('05494', '05406', '05405', '05495')
    GROUP BY ivapnpro
) stk ON stk.ivapnpro = p.ivprnpro
WHERE p.ivprstat = '05201' -- solo productos vigentes. Si SQL Server tira
                           -- error de comparacion de tipos, cambiar a
                           -- WHERE p.ivprstat = 5201 (numerico, sin comillas).
  AND p.ivprline IN (58, 398, 530, 538, 545); -- Vulcano, LEO, IRCEM, PORTEN, HIDROTEK
                                              -- agregar Stihl/Ballena aqui cuando
                                              -- se confirmen sus codigos reales.
GO

-- Usuario de solo lectura recomendado (ejecutar como administrador del ERP):
-- CREATE LOGIN catalogo_sync_ro WITH PASSWORD = 'defina-una-contrasena-robusta';
-- CREATE USER catalogo_sync_ro FOR LOGIN catalogo_sync_ro;
-- GRANT SELECT ON dbo.vw_listas_precios_publicadas TO catalogo_sync_ro;
-- (No otorgar ningun otro permiso: ni sobre tablas base, ni INSERT/UPDATE/DELETE)
