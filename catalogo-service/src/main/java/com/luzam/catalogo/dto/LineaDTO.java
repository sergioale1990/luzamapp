package com.luzam.catalogo.dto;

public class LineaDTO {
    private Integer id;
    private String nombre;
    private String logoOpcional;

    public LineaDTO(Integer id, String nombre, String logoOpcional) {
        this.id = id;
        this.nombre = nombre;
        this.logoOpcional = logoOpcional;
    }

    public Integer getId() { return id; }
    public String getNombre() { return nombre; }
    public String getLogoOpcional() { return logoOpcional; }
}
