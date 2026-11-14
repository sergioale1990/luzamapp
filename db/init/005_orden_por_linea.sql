-- Cambio de diseño: el orden de grupos/subgrupos para el PDF pasa de ser
-- global a ser especifico por linea (cada linea puede tener un "fuerte"
-- distinto y el admin quiere acomodarlo distinto en cada una). Las tablas
-- de la migracion 004 se recrean con linea_id: se recien se habian
-- agregado y no llegaron a usarse en serio, asi que no hay datos reales
-- que preservar.

USE catalogo_luzam;
GO

IF OBJECT_ID('dbo.catalogo_orden_subgrupos', 'U') IS NOT NULL
    DROP TABLE dbo.catalogo_orden_subgrupos;
GO

IF OBJECT_ID('dbo.catalogo_orden_grupos', 'U') IS NOT NULL
    DROP TABLE dbo.catalogo_orden_grupos;
GO

CREATE TABLE dbo.catalogo_orden_grupos (
    id              INT IDENTITY(1,1) PRIMARY KEY,
    linea_id        INT NOT NULL REFERENCES dbo.catalogo_lineas(id),
    grupo_nombre    NVARCHAR(150) NOT NULL,
    orden           INT NOT NULL DEFAULT 0,
    CONSTRAINT uq_orden_grupo UNIQUE (linea_id, grupo_nombre)
);
GO

CREATE TABLE dbo.catalogo_orden_subgrupos (
    id              INT IDENTITY(1,1) PRIMARY KEY,
    linea_id        INT NOT NULL REFERENCES dbo.catalogo_lineas(id),
    grupo_nombre    NVARCHAR(150) NOT NULL,
    subgrupo_nombre NVARCHAR(150) NOT NULL,
    orden           INT NOT NULL DEFAULT 0,
    CONSTRAINT uq_orden_subgrupo UNIQUE (linea_id, grupo_nombre, subgrupo_nombre)
);
GO
