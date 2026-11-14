package com.luzam.catalogo.model;

import jakarta.persistence.*;
import java.time.LocalDateTime;
import java.time.ZoneOffset;

@Entity
@Table(name = "historial_sincronizacion")
public class HistorialSincronizacion {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;

    @Column(name = "usuario_id")
    private Integer usuarioId;

    @Column(nullable = false)
    private LocalDateTime inicio = LocalDateTime.now(ZoneOffset.UTC);

    private LocalDateTime fin;

    @Column(nullable = false, length = 20)
    private String estado = "EN_CURSO";

    @Column(name = "productos_leidos")
    private Integer productosLeidos;

    @Column(name = "productos_actualizados")
    private Integer productosActualizados;

    @Column(length = 500)
    private String mensaje;

    public Integer getId() { return id; }
    public Integer getUsuarioId() { return usuarioId; }
    public void setUsuarioId(Integer usuarioId) { this.usuarioId = usuarioId; }
    public LocalDateTime getInicio() { return inicio; }
    public LocalDateTime getFin() { return fin; }
    public void setFin(LocalDateTime fin) { this.fin = fin; }
    public String getEstado() { return estado; }
    public void setEstado(String estado) { this.estado = estado; }
    public Integer getProductosLeidos() { return productosLeidos; }
    public void setProductosLeidos(Integer productosLeidos) { this.productosLeidos = productosLeidos; }
    public Integer getProductosActualizados() { return productosActualizados; }
    public void setProductosActualizados(Integer productosActualizados) { this.productosActualizados = productosActualizados; }
    public String getMensaje() { return mensaje; }
    public void setMensaje(String mensaje) { this.mensaje = mensaje; }
}
