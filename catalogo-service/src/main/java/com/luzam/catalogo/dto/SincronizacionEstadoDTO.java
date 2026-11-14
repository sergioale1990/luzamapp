package com.luzam.catalogo.dto;

import java.time.LocalDateTime;

public class SincronizacionEstadoDTO {
    private String estado;
    private LocalDateTime inicio;
    private LocalDateTime fin;
    private Integer productosLeidos;
    private Integer productosActualizados;
    private String mensaje;

    public SincronizacionEstadoDTO(String estado, LocalDateTime inicio, LocalDateTime fin,
                                    Integer productosLeidos, Integer productosActualizados, String mensaje) {
        this.estado = estado;
        this.inicio = inicio;
        this.fin = fin;
        this.productosLeidos = productosLeidos;
        this.productosActualizados = productosActualizados;
        this.mensaje = mensaje;
    }

    public String getEstado() { return estado; }
    public LocalDateTime getInicio() { return inicio; }
    public LocalDateTime getFin() { return fin; }
    public Integer getProductosLeidos() { return productosLeidos; }
    public Integer getProductosActualizados() { return productosActualizados; }
    public String getMensaje() { return mensaje; }
}
