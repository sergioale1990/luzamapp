-- Esquema inicial de la base propia del proyecto (SQL Server)
-- Esta base es independiente del ERP. sync-service solo tiene permiso
-- de lectura sobre el ERP y de lectura/escritura sobre esta base.

IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = 'catalogo_luzam')
BEGIN
    CREATE DATABASE catalogo_luzam;
END
GO

USE catalogo_luzam;
GO

IF OBJECT_ID('dbo.usuarios', 'U') IS NULL
CREATE TABLE dbo.usuarios (
    id              INT IDENTITY(1,1) PRIMARY KEY,
    usuario         NVARCHAR(50)  NOT NULL UNIQUE,
    password_hash   NVARCHAR(200) NOT NULL,
    nombre          NVARCHAR(150) NOT NULL,
    rol             NVARCHAR(20)  NOT NULL, -- valores validos: ver 006_roles.sql
    activo          BIT           NOT NULL DEFAULT 1,
    creado_en       DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

IF OBJECT_ID('dbo.catalogo_lineas', 'U') IS NULL
CREATE TABLE dbo.catalogo_lineas (
    id              INT IDENTITY(1,1) PRIMARY KEY,
    nombre          NVARCHAR(100) NOT NULL,
    activa          BIT           NOT NULL DEFAULT 1,
    orden           INT           NOT NULL DEFAULT 0,
    logo_opcional   NVARCHAR(300) NULL
);
GO

IF OBJECT_ID('dbo.catalogo_lineas_detalle', 'U') IS NULL
CREATE TABLE dbo.catalogo_lineas_detalle (
    id                      INT IDENTITY(1,1) PRIMARY KEY,
    linea_id                INT NOT NULL REFERENCES dbo.catalogo_lineas(id),
    codigo_linea_sistema    NVARCHAR(30) NOT NULL,
    CONSTRAINT uq_linea_codigo UNIQUE (codigo_linea_sistema)
);
GO

-- Nota: se descarto la tabla catalogo_precios (multiples listas por
-- producto) porque el negocio solo usa una lista (distribuidor, lista 2
-- del ERP) y el precio no varia entre listas. Precio y descuento viven
-- directamente en catalogo_productos, junto con grupo y subgrupo (que
-- son clasificaciones independientes de la linea, usadas unicamente
-- para agrupar visualmente el PDF exportado).
IF OBJECT_ID('dbo.catalogo_productos', 'U') IS NULL
CREATE TABLE dbo.catalogo_productos (
    codigo_producto     NVARCHAR(30)  NOT NULL PRIMARY KEY,
    codigo_fabrica      NVARCHAR(60)  NULL,
    descripcion         NVARCHAR(300) NOT NULL,
    linea_id            INT           NOT NULL REFERENCES dbo.catalogo_lineas(id),
    grupo_codigo        NVARCHAR(30)  NULL,
    grupo_nombre        NVARCHAR(150) NULL,
    subgrupo_codigo     NVARCHAR(30)  NULL,
    subgrupo_nombre     NVARCHAR(150) NULL,
    precio              DECIMAL(14,2) NULL,
    moneda              NVARCHAR(10)  NULL,
    descuento           DECIMAL(5,2)  NULL, -- porcentaje, ej. 12.50 = 12,5%
    stock               INT           NOT NULL DEFAULT 0, -- suma de almacenes, ver 003_agregar_stock.sql
    publicado           BIT           NOT NULL DEFAULT 0,
    orden               INT           NOT NULL DEFAULT 0,
    imagen_url          NVARCHAR(300) NULL,
    actualizado_en      DATETIME2     NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

IF OBJECT_ID('dbo.historial_sincronizacion', 'U') IS NULL
CREATE TABLE dbo.historial_sincronizacion (
    id                      INT IDENTITY(1,1) PRIMARY KEY,
    usuario_id              INT NULL REFERENCES dbo.usuarios(id),
    inicio                  DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    fin                     DATETIME2 NULL,
    estado                  NVARCHAR(20) NOT NULL DEFAULT 'EN_CURSO', -- EN_CURSO | OK | ERROR
    productos_leidos        INT NULL,
    productos_actualizados  INT NULL,
    mensaje                 NVARCHAR(500) NULL
);
GO

IF OBJECT_ID('dbo.auditoria_pdf', 'U') IS NULL
CREATE TABLE dbo.auditoria_pdf (
    id              INT IDENTITY(1,1) PRIMARY KEY,
    usuario_id      INT NOT NULL REFERENCES dbo.usuarios(id),
    linea_id        INT NOT NULL REFERENCES dbo.catalogo_lineas(id),
    fecha           DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    nombre_archivo  NVARCHAR(200) NOT NULL,
    version_datos   DATETIME2 NULL
);
GO

-- Líneas iniciales del MVP, con los codigos reales de ivprline
-- confirmados por el area comercial (julio 2026). Stihl y Ballena
-- estaban en el alcance original pero sus codigos todavia no se
-- confirmaron: se agregan mas adelante con un INSERT similar cuando
-- se tengan (ver tambien db/erp/vw_listas_precios_publicadas_ejemplo.sql).
IF NOT EXISTS (SELECT 1 FROM dbo.catalogo_lineas)
BEGIN
    INSERT INTO dbo.catalogo_lineas (nombre, activa, orden) VALUES
        (N'LEO', 1, 1),
        (N'Vulcano', 1, 2),
        (N'HIDROTEK', 1, 3),
        (N'PORTEN', 1, 4),
        (N'IRCEM', 1, 5);
END
GO

IF NOT EXISTS (SELECT 1 FROM dbo.catalogo_lineas_detalle)
BEGIN
    INSERT INTO dbo.catalogo_lineas_detalle (linea_id, codigo_linea_sistema)
    SELECT id, '398' FROM dbo.catalogo_lineas WHERE nombre = N'LEO'
    UNION ALL
    SELECT id, '58'  FROM dbo.catalogo_lineas WHERE nombre = N'Vulcano'
    UNION ALL
    SELECT id, '545' FROM dbo.catalogo_lineas WHERE nombre = N'HIDROTEK'
    UNION ALL
    SELECT id, '538' FROM dbo.catalogo_lineas WHERE nombre = N'PORTEN'
    UNION ALL
    SELECT id, '530' FROM dbo.catalogo_lineas WHERE nombre = N'IRCEM';
END
GO

-- Usuario administrador inicial (cambiar la contraseña en el primer ingreso).
-- Hash BCrypt de ejemplo para la contraseña "CambiarAhora123!" -- reemplazar en producción.
IF NOT EXISTS (SELECT 1 FROM dbo.usuarios WHERE usuario = 'admin')
BEGIN
    INSERT INTO dbo.usuarios (usuario, password_hash, nombre, rol, activo) VALUES
        ('admin', '$2b$10$IsqX6pnTVkw26yVZELUIlujrIxyCtSFcO0iWjFgtXfEPNCtO0qVYm', N'Administrador', 'ADMIN', 1);
END
GO
