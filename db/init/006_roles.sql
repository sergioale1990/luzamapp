-- Fase de accesos: los roles pasan de ADMIN/VENDEDOR a ADMIN/VENTAS/GERENCIA.
-- Los usuarios que tenian VENDEDOR pasan a VENTAS (mismo alcance que antes,
-- mas los comparativos). Se puede ejecutar varias veces sin efecto adicional.

USE catalogo_luzam;
GO

-- La restriccion original se creo sin nombre (SQL Server le puso uno
-- generado), por eso se busca por la columna y se elimina la que exista.
DECLARE @sql NVARCHAR(MAX) = N'';
SELECT @sql = @sql + N'ALTER TABLE dbo.usuarios DROP CONSTRAINT ' + QUOTENAME(cc.name) + N';'
FROM sys.check_constraints cc
JOIN sys.columns c ON c.object_id = cc.parent_object_id AND c.column_id = cc.parent_column_id
WHERE cc.parent_object_id = OBJECT_ID('dbo.usuarios') AND c.name = 'rol';
EXEC sp_executesql @sql;
GO

UPDATE dbo.usuarios SET rol = 'VENTAS' WHERE rol = 'VENDEDOR';
GO

IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name = 'CK_usuarios_rol')
    ALTER TABLE dbo.usuarios ADD CONSTRAINT CK_usuarios_rol CHECK (rol IN ('ADMIN', 'VENTAS', 'GERENCIA'));
GO
