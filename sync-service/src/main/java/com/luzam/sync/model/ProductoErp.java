package com.luzam.sync.model;

import java.math.BigDecimal;

/**
 * Representa una fila de la vista de solo lectura del ERP
 * (dbo.vw_listas_precios_publicadas), que combina ivproduc, ivlinpro,
 * ivgrupro, ivsubpro y vtdlipre (ya filtrada a lista 2 - distribuidor -
 * y a productos vigentes).
 */
public class ProductoErp {

    private final String codigoProducto;
    private final String codigoFabrica;
    private final String descripcion;
    private final String codigoLineaSistema;
    private final String grupoCodigo;
    private final String grupoNombre;
    private final String subgrupoCodigo;
    private final String subgrupoNombre;
    private final BigDecimal precio;
    private final BigDecimal descuento;
    private final String moneda;
    private final int stock;

    public ProductoErp(String codigoProducto, String codigoFabrica, String descripcion,
                        String codigoLineaSistema, String grupoCodigo, String grupoNombre,
                        String subgrupoCodigo, String subgrupoNombre,
                        BigDecimal precio, BigDecimal descuento, String moneda, int stock) {
        this.codigoProducto = limpiar(codigoProducto);
        this.codigoFabrica = limpiar(codigoFabrica);
        this.descripcion = limpiar(descripcion);
        this.codigoLineaSistema = limpiar(codigoLineaSistema);
        this.grupoCodigo = limpiar(grupoCodigo);
        this.grupoNombre = limpiar(grupoNombre);
        this.subgrupoCodigo = limpiar(subgrupoCodigo);
        this.subgrupoNombre = limpiar(subgrupoNombre);
        this.precio = precio;
        this.descuento = descuento;
        this.moneda = limpiar(moneda);
        this.stock = stock;
    }

    private static String limpiar(String valor) {
        return valor == null ? null : valor.trim();
    }

    public String getCodigoProducto() { return codigoProducto; }
    public String getCodigoFabrica() { return codigoFabrica; }
    public String getDescripcion() { return descripcion; }
    public String getCodigoLineaSistema() { return codigoLineaSistema; }
    public String getGrupoCodigo() { return grupoCodigo; }
    public String getGrupoNombre() { return grupoNombre; }
    public String getSubgrupoCodigo() { return subgrupoCodigo; }
    public String getSubgrupoNombre() { return subgrupoNombre; }
    public BigDecimal getPrecio() { return precio; }
    public BigDecimal getDescuento() { return descuento; }
    public String getMoneda() { return moneda; }
    public int getStock() { return stock; }
}
