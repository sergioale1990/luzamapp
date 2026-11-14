package com.luzam.catalogo.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

/**
 * Orden manual (no alfabetico) en que un grupo debe aparecer al exportar
 * el PDF de una linea especifica. Es por linea (no global): cada linea
 * puede tener un "fuerte" distinto que conviene mostrar primero.
 */
@Entity
@Table(name = "catalogo_orden_grupos",
        uniqueConstraints = @UniqueConstraint(columnNames = {"linea_id", "grupo_nombre"}))
public class OrdenGrupo {

    // Integer, no Long: la columna es INT IDENTITY (igual que el resto de
    // las tablas del proyecto, ej. catalogo_lineas), no BIGINT.
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;

    @Column(name = "linea_id", nullable = false)
    private Integer lineaId;

    @Column(name = "grupo_nombre", nullable = false, length = 150)
    private String grupoNombre;

    @Column(nullable = false)
    private int orden;

    public Integer getId() { return id; }
    public Integer getLineaId() { return lineaId; }
    public void setLineaId(Integer lineaId) { this.lineaId = lineaId; }
    public String getGrupoNombre() { return grupoNombre; }
    public void setGrupoNombre(String grupoNombre) { this.grupoNombre = grupoNombre; }
    public int getOrden() { return orden; }
    public void setOrden(int orden) { this.orden = orden; }
}
