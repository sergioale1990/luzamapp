package com.luzam.catalogo.model;

import jakarta.persistence.*;

@Entity
@Table(name = "catalogo_lineas_detalle")
public class LineaDetalle {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "linea_id", nullable = false)
    private Linea linea;

    @Column(name = "codigo_linea_sistema", nullable = false, unique = true, length = 30)
    private String codigoLineaSistema;

    public Integer getId() { return id; }
    public Linea getLinea() { return linea; }
    public void setLinea(Linea linea) { this.linea = linea; }
    public String getCodigoLineaSistema() { return codigoLineaSistema; }
    public void setCodigoLineaSistema(String codigoLineaSistema) { this.codigoLineaSistema = codigoLineaSistema; }
}
