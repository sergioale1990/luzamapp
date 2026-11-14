-- Fase 2: agrega la columna de stock disponible a catalogo_productos.
-- Este script corre despues de 001_schema_catalogo.sql, que ya se
-- ejecuto contra una base con productos reales cargados (por eso es un
-- ALTER TABLE aparte, y no un cambio directo en 001: ese archivo solo
-- crea las tablas si no existen, nunca las modifica).

USE catalogo_luzam;
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.columns
    WHERE object_id = OBJECT_ID('dbo.catalogo_productos') AND name = 'stock'
)
BEGIN
    ALTER TABLE dbo.catalogo_productos ADD stock INT NOT NULL DEFAULT 0;
END
GO
