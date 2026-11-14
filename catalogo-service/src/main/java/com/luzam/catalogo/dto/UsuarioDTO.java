package com.luzam.catalogo.dto;

import com.luzam.catalogo.model.Usuario;

import java.time.LocalDateTime;

/** Usuario tal como lo ve el panel de administracion (nunca incluye el hash). */
public class UsuarioDTO {
    private final Integer id;
    private final String usuario;
    private final String nombre;
    private final String rol;
    private final boolean activo;
    private final LocalDateTime creadoEn;

    public UsuarioDTO(Usuario u) {
        this.id = u.getId();
        this.usuario = u.getUsuario();
        this.nombre = u.getNombre();
        this.rol = u.getRol().name();
        this.activo = u.isActivo();
        this.creadoEn = u.getCreadoEn();
    }

    public Integer getId() { return id; }
    public String getUsuario() { return usuario; }
    public String getNombre() { return nombre; }
    public String getRol() { return rol; }
    public boolean isActivo() { return activo; }
    public LocalDateTime getCreadoEn() { return creadoEn; }
}
