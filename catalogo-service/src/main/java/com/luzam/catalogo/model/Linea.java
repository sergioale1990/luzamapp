package com.luzam.catalogo.model;

import jakarta.persistence.*;

@Entity
@Table(name = "catalogo_lineas")
public class Linea {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;

    @Column(nullable = false, length = 100)
    private String nombre;

    @Column(nullable = false)
    private boolean activa = true;

    @Column(nullable = false)
    private int orden = 0;

    @Column(name = "logo_opcional", length = 300)
    private String logoOpcional;

    public Integer getId() { return id; }
    public String getNombre() { return nombre; }
    public void setNombre(String nombre) { this.nombre = nombre; }
    public boolean isActiva() { return activa; }
    public void setActiva(boolean activa) { this.activa = activa; }
    public int getOrden() { return orden; }
    public void setOrden(int orden) { this.orden = orden; }
    public String getLogoOpcional() { return logoOpcional; }
    public void setLogoOpcional(String logoOpcional) { this.logoOpcional = logoOpcional; }
}
