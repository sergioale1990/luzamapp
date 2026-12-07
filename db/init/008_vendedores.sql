-- Nombres de los vendedores del ERP, para el tablero de distribuidores.
-- El codigo de vendedor de cada venta (vtvtapro.vtvpcven) es un codigo de
-- persona: su nombre esta en epersona. Se copia aqui en cada actualizacion
-- de datos para que el tablero no tenga que consultar el ERP.
-- Se puede ejecutar varias veces.

USE catalogo_luzam;
GO

IF OBJECT_ID('dbo.dist_vendedores', 'U') IS NULL
CREATE TABLE dbo.dist_vendedores (
    codigo  NVARCHAR(30)  NOT NULL PRIMARY KEY,
    nombre  NVARCHAR(200) NOT NULL
);
GO
