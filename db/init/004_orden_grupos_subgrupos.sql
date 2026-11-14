-- Orden manual de grupos y subgrupos para la exportacion en PDF (antes se
-- ordenaban siempre alfabeticamente). El orden es global, no por linea:
-- grupo/subgrupo son clasificaciones del ERP independientes de la linea
-- (ver db/erp/vw_listas_precios_publicadas_ejemplo.sql), asi que "Bombas"
-- se ordena igual sin importar en que linea aparezca.
--
-- catalogo_orden_subgrupos usa (grupo_nombre, subgrupo_nombre) como clave
-- compuesta -- no solo subgrupo_nombre -- porque el orden se define "dentro
-- de" un grupo (ej. "Bomba periferica" antes que "Bomba centrifuga" dentro
-- de "Bombas"), y en teoria el mismo subgrupo podria coexistir bajo mas de
-- un grupo con un orden distinto en cada uno.

USE catalogo_luzam;
GO

IF OBJECT_ID('dbo.catalogo_orden_grupos', 'U') IS NULL
CREATE TABLE dbo.catalogo_orden_grupos (
    id              INT IDENTITY(1,1) PRIMARY KEY,
    grupo_nombre    NVARCHAR(150) NOT NULL,
    orden           INT NOT NULL DEFAULT 0,
    CONSTRAINT uq_orden_grupo UNIQUE (grupo_nombre)
);
GO

IF OBJECT_ID('dbo.catalogo_orden_subgrupos', 'U') IS NULL
CREATE TABLE dbo.catalogo_orden_subgrupos (
    id              INT IDENTITY(1,1) PRIMARY KEY,
    grupo_nombre    NVARCHAR(150) NOT NULL,
    subgrupo_nombre NVARCHAR(150) NOT NULL,
    orden           INT NOT NULL DEFAULT 0,
    CONSTRAINT uq_orden_subgrupo UNIQUE (grupo_nombre, subgrupo_nombre)
);
GO
