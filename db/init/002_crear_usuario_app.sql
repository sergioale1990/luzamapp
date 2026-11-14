-- Crea el login/usuario de aplicacion con permisos de lectura y
-- escritura sobre la base propia del proyecto (catalogo_luzam).
-- La contrasena se pasa por variable de sqlcmd (-v CatalogoAppPassword=...),
-- nunca queda escrita en este archivo.

USE master;
GO
IF NOT EXISTS (SELECT * FROM sys.server_principals WHERE name = 'catalogo_app')
BEGIN
    CREATE LOGIN catalogo_app WITH PASSWORD = '$(CatalogoAppPassword)', CHECK_POLICY = ON;
END
GO

USE catalogo_luzam;
GO
IF NOT EXISTS (SELECT * FROM sys.database_principals WHERE name = 'catalogo_app')
BEGIN
    CREATE USER catalogo_app FOR LOGIN catalogo_app;
    ALTER ROLE db_datareader ADD MEMBER catalogo_app;
    ALTER ROLE db_datawriter ADD MEMBER catalogo_app;
END
GO
