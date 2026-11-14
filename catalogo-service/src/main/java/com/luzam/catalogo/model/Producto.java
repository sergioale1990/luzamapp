package com.luzam.catalogo.model;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.time.ZoneOffset;

@Entity
@Table(name = "catalogo_productos")
public class Producto {

    @Id
    @Column(name = "codigo_producto", length = 30)
    private String codigoProducto;

    @Column(name = "codigo_fabrica", length = 60)
    private String codigoFabrica;

    @Column(nullable = false, length = 300)
    private String descripcion;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "linea_id", nullable = false)
    private Linea linea;

    // Grupo y subgrupo son clasificaciones del ERP independientes de la
    // linea (no jerarquicas). Se usan solo para agrupar visualmente el
    // PDF exportado; no son filtros de busqueda en el MVP.
    @Column(name = "grupo_codigo", length = 30)
    private String grupoCodigo;

    @Column(name = "grupo_nombre", length = 150)
    private String grupoNombre;

    @Column(name = "subgrupo_codigo", length = 30)
    private String subgrupoCodigo;

    @Column(name = "subgrupo_nombre", length = 150)
    private String subgrupoNombre;

    // Precio y descuento de la lista distribuidor (lista 2 del ERP).
    // El precio no varia entre listas; el descuento si, y es lo unico
    // que distingue una lista de otra.
    @Column(precision = 14, scale = 2)
    private BigDecimal precio;

    @Column(length = 10)
    private String moneda;

    @Column(precision = 5, scale = 2)
    private BigDecimal descuento;

    // Suma del stock disponible (no reservado) entre los almacenes
    // activos del ERP (ivalmpro.ivapstdi). Fase 2; no se desglosa por
    // almacen todavia.
    @Column(nullable = false)
    private int stock = 0;

    @Column(nullable = false)
    private boolean publicado = false;

    @Column(nullable = false)
    private int orden = 0;

    @Column(name = "imagen_url", length = 300)
    private String imagenUrl;

    @Column(name = "actualizado_en", nullable = false)
    private LocalDateTime actualizadoEn = LocalDateTime.now(ZoneOffset.UTC);

    public String getCodigoProducto() { return codigoProducto; }
    public void setCodigoProducto(String codigoProducto) { this.codigoProducto = codigoProducto; }
    public String getCodigoFabrica() { return codigoFabrica; }
    public void setCodigoFabrica(String codigoFabrica) { this.codigoFabrica = codigoFabrica; }
    public String getDescripcion() { return descripcion; }
    public void setDescripcion(String descripcion) { this.descripcion = descripcion; }
    public Linea getLinea() { return linea; }
    public void setLinea(Linea linea) { this.linea = linea; }
    public String getGrupoCodigo() { return grupoCodigo; }
    public void setGrupoCodigo(String grupoCodigo) { this.grupoCodigo = grupoCodigo; }
    public String getGrupoNombre() { return grupoNombre; }
    public void setGrupoNombre(String grupoNombre) { this.grupoNombre = grupoNombre; }
    public String getSubgrupoCodigo() { return subgrupoCodigo; }
    public void setSubgrupoCodigo(String subgrupoCodigo) { this.subgrupoCodigo = subgrupoCodigo; }
    public String getSubgrupoNombre() { return subgrupoNombre; }
    public void setSubgrupoNombre(String subgrupoNombre) { this.subgrupoNombre = subgrupoNombre; }
    public BigDecimal getPrecio() { return precio; }
    public void setPrecio(BigDecimal precio) { this.precio = precio; }
    public String getMoneda() { return moneda; }
    public void setMoneda(String moneda) { this.moneda = moneda; }
    public BigDecimal getDescuento() { return descuento; }
    public void setDescuento(BigDecimal descuento) { this.descuento = descuento; }
    public int getStock() { return stock; }
    public void setStock(int stock) { this.stock = stock; }
    public boolean isPublicado() { return publicado; }
    public void setPublicado(boolean publicado) { this.publicado = publicado; }
    public int getOrden() { return orden; }
    public void setOrden(int orden) { this.orden = orden; }
    public String getImagenUrl() { return imagenUrl; }
    public void setImagenUrl(String imagenUrl) { this.imagenUrl = imagenUrl; }
    public LocalDateTime getActualizadoEn() { return actualizadoEn; }
    public void setActualizadoEn(LocalDateTime actualizadoEn) { this.actualizadoEn = actualizadoEn; }
}
