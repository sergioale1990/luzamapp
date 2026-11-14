package com.luzam.catalogo.dto;

/**
 * Datos para crear o modificar un usuario. Al crear se usan todos los
 * campos; al modificar se ignoran "usuario" y "password" (la contrasena
 * se cambia con su propio endpoint). La validacion vive en UsuarioService
 * para poder responder con un mensaje claro en español.
 */
public class UsuarioRequest {
    private String usuario;
    private String nombre;
    private String rol;
    private String password;
    private Boolean activo;

    public String getUsuario() { return usuario; }
    public void setUsuario(String usuario) { this.usuario = usuario; }
    public String getNombre() { return nombre; }
    public void setNombre(String nombre) { this.nombre = nombre; }
    public String getRol() { return rol; }
    public void setRol(String rol) { this.rol = rol; }
    public String getPassword() { return password; }
    public void setPassword(String password) { this.password = password; }
    public Boolean getActivo() { return activo; }
    public void setActivo(Boolean activo) { this.activo = activo; }
}
