package com.luzam.catalogo.dto;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public class ProductoDTO {
    private String codigoProducto;
    private String codigoFabrica;
    private String descripcion;
    private String grupoNombre;
    private String subgrupoNombre;
    private boolean publicado;
    private String imagenUrl;
    private BigDecimal precio;
    private String moneda;
    private BigDecimal descuento;
    private int stock;
    private LocalDateTime fechaActualizacion;

    public ProductoDTO(String codigoProducto, String codigoFabrica, String descripcion,
                        String grupoNombre, String subgrupoNombre, boolean publicado,
                        String imagenUrl, BigDecimal precio, String moneda,
                        BigDecimal descuento, int stock, LocalDateTime fechaActualizacion) {
        this.codigoProducto = codigoProducto;
        this.codigoFabrica = codigoFabrica;
        this.descripcion = descripcion;
        this.grupoNombre = grupoNombre;
        this.subgrupoNombre = subgrupoNombre;
        this.publicado = publicado;
        this.imagenUrl = imagenUrl;
        this.precio = precio;
        this.moneda = moneda;
        this.descuento = descuento;
        this.stock = stock;
        this.fechaActualizacion = fechaActualizacion;
    }

    public String getCodigoProducto() { return codigoProducto; }
    public String getCodigoFabrica() { return codigoFabrica; }
    public String getDescripcion() { return descripcion; }
    public String getGrupoNombre() { return grupoNombre; }
    public String getSubgrupoNombre() { return subgrupoNombre; }
    public boolean isPublicado() { return publicado; }
    public String getImagenUrl() { return imagenUrl; }
    public BigDecimal getPrecio() { return precio; }
    public String getMoneda() { return moneda; }
    public BigDecimal getDescuento() { return descuento; }
    public int getStock() { return stock; }
    public LocalDateTime getFechaActualizacion() { return fechaActualizacion; }
}
