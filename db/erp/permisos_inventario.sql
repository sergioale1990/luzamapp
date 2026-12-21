-- ============================================================================
-- Permisos de lectura para el tablero de inventario, rotacion y abastecimiento
-- (Gerencia de Logistica). Solo SELECT, en las dos bases. No crea usuarios:
-- eso ya lo hace crear_usuarios_erp.sql, que tambien incluye estos permisos.
-- Ejecutar completo en SQL Server Management Studio.
-- ============================================================================

USE orixdbs2;
GO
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
GRANT SELECT ON dbo.cobtcamb TO luzam_reportes;   -- tipos de cambio
GO

USE orixdbs;
GO
GRANT SELECT ON dbo.ivtraspa TO luzam_reportes;
GRANT SELECT ON dbo.ivdtrasp TO luzam_reportes;
GRANT SELECT ON dbo.ivcomloc TO luzam_reportes;
GRANT SELECT ON dbo.ivdcoloc TO luzam_reportes;
GRANT SELECT ON dbo.ivrecpro TO luzam_reportes;
GRANT SELECT ON dbo.ivdrepro TO luzam_reportes;
GRANT SELECT ON dbo.ivconteo TO luzam_reportes;
GRANT SELECT ON dbo.ivdcoteo TO luzam_reportes;
GRANT SELECT ON dbo.coprovee TO luzam_reportes;
GRANT SELECT ON dbo.coordcom TO luzam_reportes;
GRANT SELECT ON dbo.ivgrupro TO luzam_reportes;
GRANT SELECT ON dbo.ivsubpro TO luzam_reportes;
GRANT SELECT ON dbo.cobtcamb TO luzam_reportes;   -- tipos de cambio
GO

-- ------------------------------- Comprobacion -------------------------------
-- Debe devolver 13 filas en cada base. Para la otra base, cambiar el USE.
SELECT o.name AS tabla, pe.permission_name AS permiso
FROM sys.database_permissions pe
JOIN sys.database_principals pr ON pr.principal_id = pe.grantee_principal_id
JOIN sys.objects o ON o.object_id = pe.major_id
WHERE pr.name = 'luzam_reportes' AND pe.class = 1
  AND o.name IN ('ivtraspa','ivdtrasp','ivcomloc','ivdcoloc','ivrecpro','ivdrepro',
                 'ivconteo','ivdcoteo','coprovee','coordcom','ivgrupro','ivsubpro','cobtcamb')
ORDER BY o.name;
GO
