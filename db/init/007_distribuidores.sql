-- Inteligencia de negocio de distribuidores (analitica-service).
--   dist_asesores / dist_distribuidores: la cartera. A que asesor, ciudad y
--     sucursal pertenece cada distribuidor. Es una clasificacion PROPIA de este
--     sistema; no se escribe en el ERP. Los datos iniciales los carga el
--     servicio al arrancar (analitica-service/src/semilla_cartera.json).
--   dist_ventas_mes / dist_totales_mes: resumen mensual que el servicio
--     reconstruye cada noche desde el ERP. El tablero lee de aqui, nunca del ERP.
--   dist_cargas: historial de esas reconstrucciones.
-- Las fechas se guardan como texto ISO (AAAA-MM-DDThh:mm:ss) y los meses como
-- AAAA-MM. Se puede ejecutar varias veces.
-- Si se cambia algo aqui, cambiar tambien ESQUEMA_SQLITE en almacen.py.

USE catalogo_luzam;
GO

IF OBJECT_ID('dbo.dist_asesores', 'U') IS NULL
CREATE TABLE dbo.dist_asesores (
    id               INT IDENTITY(1,1) PRIMARY KEY,
    nombre           NVARCHAR(100) NOT NULL,
    sucursal         NVARCHAR(20)  NOT NULL,   -- TARIJA | SUCRE | LA PAZ
    codigo_vendedor  NVARCHAR(30)  NULL,       -- codigo del vendedor en el ERP (vtvpcven), opcional
    activo           INT           NOT NULL DEFAULT 1,
    CONSTRAINT uq_dist_asesor_nombre UNIQUE (nombre)
);
GO

IF OBJECT_ID('dbo.dist_distribuidores', 'U') IS NULL
CREATE TABLE dbo.dist_distribuidores (
    codigo_cliente   NVARCHAR(30)  NOT NULL PRIMARY KEY,  -- codigo del cliente en el ERP
    nombre           NVARCHAR(200) NOT NULL,
    ciudad           NVARCHAR(60)  NOT NULL,
    asesor_id        INT           NOT NULL REFERENCES dbo.dist_asesores(id),
    observacion      NVARCHAR(300) NULL,
    activo           INT           NOT NULL DEFAULT 1,
    actualizado_en   NVARCHAR(30)  NULL,
    actualizado_por  NVARCHAR(50)  NULL
);
GO

IF OBJECT_ID('dbo.dist_ventas_mes', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.dist_ventas_mes (
        mes               CHAR(7)       NOT NULL,
        codigo_cliente    NVARCHAR(30)  NOT NULL,
        almacen           NVARCHAR(10)  NOT NULL,
        linea_id          NVARCHAR(30)  NOT NULL,
        linea_nombre      NVARCHAR(150) NOT NULL,
        vendedor          NVARCHAR(30)  NOT NULL,
        ventas            DECIMAL(18,2) NOT NULL,
        margen            DECIMAL(18,2) NOT NULL,
        ventas_sin_costo  DECIMAL(18,2) NOT NULL,
        renglones         INT           NOT NULL
    );
    CREATE INDEX ix_dist_ventas_mes ON dbo.dist_ventas_mes (mes, codigo_cliente);
END
GO

IF OBJECT_ID('dbo.dist_totales_mes', 'U') IS NULL
CREATE TABLE dbo.dist_totales_mes (
    mes      CHAR(7)       NOT NULL,
    almacen  NVARCHAR(10)  NOT NULL,
    ventas   DECIMAL(18,2) NOT NULL
);
GO

IF OBJECT_ID('dbo.dist_cargas', 'U') IS NULL
CREATE TABLE dbo.dist_cargas (
    id        INT IDENTITY(1,1) PRIMARY KEY,
    inicio    NVARCHAR(30)  NOT NULL,
    fin       NVARCHAR(30)  NULL,
    estado    NVARCHAR(20)  NOT NULL,   -- EN_CURSO | OK | ERROR
    desde     CHAR(7)       NULL,
    hasta     CHAR(7)       NULL,
    filas     INT           NULL,
    usuario   NVARCHAR(50)  NULL,
    mensaje   NVARCHAR(500) NULL
);
GO
