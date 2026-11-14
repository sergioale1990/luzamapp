package com.luzam.catalogo.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

/**
 * Orden manual de un subgrupo dentro de un grupo, especifico de una
 * linea (ver OrdenGrupo). La clave es linea+grupo+subgrupo: el mismo
 * subgrupo puede tener un orden distinto en cada linea donde aparezca.
 */
@Entity
@Table(name = "catalogo_orden_subgrupos",
        uniqueConstraints = @UniqueConstraint(columnNames = {"linea_id", "grupo_nombre", "subgrupo_nombre"}))
public class OrdenSubgrupo {

    // Integer, no Long: la columna es INT IDENTITY (igual que el resto de
    // las tablas del proyecto), no BIGINT.
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;

    @Column(name = "linea_id", nullable = false)
    private Integer lineaId;

    @Column(name = "grupo_nombre", nullable = false, length = 150)
    private String grupoNombre;

    @Column(name = "subgrupo_nombre", nullable = false, length = 150)
    private String subgrupoNombre;

    @Column(nullable = false)
    private int orden;

    public Integer getId() { return id; }
    public Integer getLineaId() { return lineaId; }
    public void setLineaId(Integer lineaId) { this.lineaId = lineaId; }
    public String getGrupoNombre() { return grupoNombre; }
    public void setGrupoNombre(String grupoNombre) { this.grupoNombre = grupoNombre; }
    public String getSubgrupoNombre() { return subgrupoNombre; }
    public void setSubgrupoNombre(String subgrupoNombre) { this.subgrupoNombre = subgrupoNombre; }
    public int getOrden() { return orden; }
    public void setOrden(int orden) { this.orden = orden; }
}
