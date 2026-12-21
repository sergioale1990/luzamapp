-- =====================================================================
-- Usuarios del sistema web LUZAM en el ERP (reemplazan el uso de "sa").
-- Compatible con SQL Server 2008 R2. Ejecutar en SSMS como administrador.
--
-- Crea tres logins, cada uno con el minimo permiso que necesita:
--   catalogo_sync_ro  -> sync-service: SELECT solo sobre la vista de precios.
--   luzam_reportes    -> analitica-service (reportes): SELECT sobre 10 tablas.
--                        No puede modificar nada.
--   luzam_actualiza   -> analitica-service (actualizaciones masivas): SELECT
--                        sobre 3 tablas y UPDATE solo de las columnas que la
--                        aplicacion modifica. Sin INSERT ni DELETE.
--
-- ANTES DE EJECUTAR:
--   1. Reemplazar las tres contrasenas CAMBIAR_... por contrasenas propias
--      (distintas entre si) y anotarlas para el archivo .env.
--   2. El script aplica los permisos en orixdbs2 (pruebas) y en orixdbs
--      (trabajo). Si solo quieres una, borra el otro bloque.
--   3. Se puede ejecutar mas de una vez: no duplica nada.
-- =====================================================================

USE master;
GO
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'catalogo_sync_ro')
    CREATE LOGIN catalogo_sync_ro WITH PASSWORD = 'CAMBIAR_clave_sync_1', CHECK_POLICY = ON, CHECK_EXPIRATION = OFF;
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'luzam_reportes')
    CREATE LOGIN luzam_reportes WITH PASSWORD = 'CAMBIAR_clave_reportes_2', CHECK_POLICY = ON, CHECK_EXPIRATION = OFF;
IF NOT EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'luzam_actualiza')
    CREATE LOGIN luzam_actualiza WITH PASSWORD = 'CAMBIAR_clave_actualiza_3', CHECK_POLICY = ON, CHECK_EXPIRATION = OFF;
GO

-- ============================ orixdbs2 (pruebas) ============================
USE orixdbs2;
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'catalogo_sync_ro')
    CREATE USER catalogo_sync_ro FOR LOGIN catalogo_sync_ro;
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'luzam_reportes')
    CREATE USER luzam_reportes FOR LOGIN luzam_reportes;
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'luzam_actualiza')
    CREATE USER luzam_actualiza FOR LOGIN luzam_actualiza;
GO
-- sync-service: solo la vista (debe existir; ver vw_listas_precios_publicadas_ejemplo.sql)
IF OBJECT_ID('dbo.vw_listas_precios_publicadas', 'V') IS NOT NULL
    GRANT SELECT ON dbo.vw_listas_precios_publicadas TO catalogo_sync_ro;
ELSE
    PRINT 'AVISO (orixdbs2): falta crear dbo.vw_listas_precios_publicadas; vuelve a ejecutar este script despues.';
GO
-- Reportes: solo lectura
GRANT SELECT ON dbo.ivproduc TO luzam_reportes;
GRANT SELECT ON dbo.ivlinpro TO luzam_reportes;
GRANT SELECT ON dbo.ivkardex TO luzam_reportes;
GRANT SELECT ON dbo.ivalmpro TO luzam_reportes;
GRANT SELECT ON dbo.vtvtapro TO luzam_reportes;
GRANT SELECT ON dbo.vtdetvta TO luzam_reportes;
GRANT SELECT ON dbo.vtdlipre TO luzam_reportes;
GRANT SELECT ON dbo.ccmaecli TO luzam_reportes;
GRANT SELECT ON dbo.ccpercli TO luzam_reportes;
GRANT SELECT ON dbo.epersona TO luzam_reportes;
GO

-- Devoluciones (notas de credito): los reportes de ventas son netos de devoluciones.
GRANT SELECT ON dbo.vtdevpro TO luzam_reportes;
GRANT SELECT ON dbo.vtdetdev TO luzam_reportes;
GO

-- Tablero de inventario, rotacion y abastecimiento (Gerencia de Logistica).
-- El stock, el producto, la linea, el kardex y el catalogo de codigos ya estan
-- arriba; esto agrega abastecimiento, traslados y conteos fisicos.
GRANT SELECT ON dbo.ivtraspa TO luzam_reportes;   -- traspasos entre almacenes
GRANT SELECT ON dbo.ivdtrasp TO luzam_reportes;
GRANT SELECT ON dbo.ivcomloc TO luzam_reportes;   -- ingresos por compra local
GRANT SELECT ON dbo.ivdcoloc TO luzam_reportes;
GRANT SELECT ON dbo.ivrecpro TO luzam_reportes;   -- recepciones de producto
GRANT SELECT ON dbo.ivdrepro TO luzam_reportes;
GRANT SELECT ON dbo.ivconteo TO luzam_reportes;   -- conteos fisicos
GRANT SELECT ON dbo.ivdcoteo TO luzam_reportes;
GRANT SELECT ON dbo.coprovee TO luzam_reportes;   -- maestro de proveedores
GRANT SELECT ON dbo.coordcom TO luzam_reportes;   -- ordenes de compra (en desuso)
GRANT SELECT ON dbo.ivgrupro TO luzam_reportes;   -- grupos y subgrupos de producto
GRANT SELECT ON dbo.ivsubpro TO luzam_reportes;
GRANT SELECT ON dbo.cobtcamb TO luzam_reportes;   -- tipos de cambio (costo de reposicion)
GO

-- Reporte del taller (modulo vs*) y catalogo general de codigos.
GRANT SELECT ON dbo.vsevtase TO luzam_reportes;
GRANT SELECT ON dbo.vsdvtase TO luzam_reportes;
GRANT SELECT ON dbo.vsclaser TO luzam_reportes;
GRANT SELECT ON dbo.vsproduc TO luzam_reportes;
GRANT SELECT ON dbo.vsdserea TO luzam_reportes;
GRANT SELECT ON dbo.vspsvcio TO luzam_reportes;
GRANT SELECT ON dbo.vsrotvse TO luzam_reportes;
GRANT SELECT ON dbo.vsordtra TO luzam_reportes;
GRANT SELECT ON dbo.vsobjeto TO luzam_reportes;
GRANT SELECT ON dbo.cobparam TO luzam_reportes;
GO
-- Actualizaciones masivas: lectura de 3 tablas y UPDATE solo de estas columnas
GRANT SELECT ON dbo.vtdlipre TO luzam_actualiza;
GRANT SELECT ON dbo.ivproduc TO luzam_actualiza;
GRANT SELECT ON dbo.ivalmpro TO luzam_actualiza;
GRANT UPDATE (vtdlprec, vtdlmone) ON dbo.vtdlipre TO luzam_actualiza;
GRANT UPDATE (ivprdesc) ON dbo.ivproduc TO luzam_actualiza;
GRANT UPDATE (ivapcuus, ivapcubs, ivapctus, ivapctbs) ON dbo.ivalmpro TO luzam_actualiza;
GO

-- ============================ orixdbs (trabajo) =============================
USE orixdbs;
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'catalogo_sync_ro')
    CREATE USER catalogo_sync_ro FOR LOGIN catalogo_sync_ro;
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'luzam_reportes')
    CREATE USER luzam_reportes FOR LOGIN luzam_reportes;
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'luzam_actualiza')
    CREATE USER luzam_actualiza FOR LOGIN luzam_actualiza;
GO
IF OBJECT_ID('dbo.vw_listas_precios_publicadas', 'V') IS NOT NULL
    GRANT SELECT ON dbo.vw_listas_precios_publicadas TO catalogo_sync_ro;
ELSE
    PRINT 'AVISO (orixdbs): falta crear dbo.vw_listas_precios_publicadas; vuelve a ejecutar este script despues.';
GO
GRANT SELECT ON dbo.ivproduc TO luzam_reportes;
GRANT SELECT ON dbo.ivlinpro TO luzam_reportes;
GRANT SELECT ON dbo.ivkardex TO luzam_reportes;
GRANT SELECT ON dbo.ivalmpro TO luzam_reportes;
GRANT SELECT ON dbo.vtvtapro TO luzam_reportes;
GRANT SELECT ON dbo.vtdetvta TO luzam_reportes;
GRANT SELECT ON dbo.vtdlipre TO luzam_reportes;
GRANT SELECT ON dbo.ccmaecli TO luzam_reportes;
GRANT SELECT ON dbo.ccpercli TO luzam_reportes;
GRANT SELECT ON dbo.epersona TO luzam_reportes;
GO

-- Devoluciones (notas de credito): los reportes de ventas son netos de devoluciones.
GRANT SELECT ON dbo.vtdevpro TO luzam_reportes;
GRANT SELECT ON dbo.vtdetdev TO luzam_reportes;
GO

-- Tablero de inventario, rotacion y abastecimiento (Gerencia de Logistica).
-- El stock, el producto, la linea, el kardex y el catalogo de codigos ya estan
-- arriba; esto agrega abastecimiento, traslados y conteos fisicos.
GRANT SELECT ON dbo.ivtraspa TO luzam_reportes;   -- traspasos entre almacenes
GRANT SELECT ON dbo.ivdtrasp TO luzam_reportes;
GRANT SELECT ON dbo.ivcomloc TO luzam_reportes;   -- ingresos por compra local
GRANT SELECT ON dbo.ivdcoloc TO luzam_reportes;
GRANT SELECT ON dbo.ivrecpro TO luzam_reportes;   -- recepciones de producto
GRANT SELECT ON dbo.ivdrepro TO luzam_reportes;
GRANT SELECT ON dbo.ivconteo TO luzam_reportes;   -- conteos fisicos
GRANT SELECT ON dbo.ivdcoteo TO luzam_reportes;
GRANT SELECT ON dbo.coprovee TO luzam_reportes;   -- maestro de proveedores
GRANT SELECT ON dbo.coordcom TO luzam_reportes;   -- ordenes de compra (en desuso)
GRANT SELECT ON dbo.ivgrupro TO luzam_reportes;   -- grupos y subgrupos de producto
GRANT SELECT ON dbo.ivsubpro TO luzam_reportes;
GRANT SELECT ON dbo.cobtcamb TO luzam_reportes;   -- tipos de cambio (costo de reposicion)
GO

-- Reporte del taller (modulo vs*) y catalogo general de codigos.
GRANT SELECT ON dbo.vsevtase TO luzam_reportes;
GRANT SELECT ON dbo.vsdvtase TO luzam_reportes;
GRANT SELECT ON dbo.vsclaser TO luzam_reportes;
GRANT SELECT ON dbo.vsproduc TO luzam_reportes;
GRANT SELECT ON dbo.vsdserea TO luzam_reportes;
GRANT SELECT ON dbo.vspsvcio TO luzam_reportes;
GRANT SELECT ON dbo.vsrotvse TO luzam_reportes;
GRANT SELECT ON dbo.vsordtra TO luzam_reportes;
GRANT SELECT ON dbo.vsobjeto TO luzam_reportes;
GRANT SELECT ON dbo.cobparam TO luzam_reportes;
GO
GRANT SELECT ON dbo.vtdlipre TO luzam_actualiza;
GRANT SELECT ON dbo.ivproduc TO luzam_actualiza;
GRANT SELECT ON dbo.ivalmpro TO luzam_actualiza;
GRANT UPDATE (vtdlprec, vtdlmone) ON dbo.vtdlipre TO luzam_actualiza;
GRANT UPDATE (ivprdesc) ON dbo.ivproduc TO luzam_actualiza;
GRANT UPDATE (ivapcuus, ivapcubs, ivapctus, ivapctbs) ON dbo.ivalmpro TO luzam_actualiza;
GO

-- ============================ Comprobacion ==================================
-- Lista los permisos concedidos en la base actual (orixdbs). Para revisar
-- orixdbs2, ejecutar "USE orixdbs2;" y repetir esta consulta.
SELECT pr.name AS usuario, pe.permission_name AS permiso, o.name AS objeto, c.name AS columna
FROM sys.database_permissions pe
JOIN sys.database_principals pr ON pr.principal_id = pe.grantee_principal_id
LEFT JOIN sys.objects o ON o.object_id = pe.major_id AND pe.class = 1
LEFT JOIN sys.columns c ON c.object_id = pe.major_id AND c.column_id = pe.minor_id AND pe.minor_id > 0
WHERE pr.name IN ('catalogo_sync_ro', 'luzam_reportes', 'luzam_actualiza') AND pe.class = 1
ORDER BY pr.name, o.name, pe.permission_name, c.name;
GO
