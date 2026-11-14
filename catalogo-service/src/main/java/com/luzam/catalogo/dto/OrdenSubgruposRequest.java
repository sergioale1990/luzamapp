package com.luzam.catalogo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

import java.util.List;

public class OrdenSubgruposRequest {

    @NotNull
    private Integer lineaId;

    @NotBlank
    private String grupo;

    @NotEmpty
    private List<String> nombres;

    public Integer getLineaId() { return lineaId; }
    public void setLineaId(Integer lineaId) { this.lineaId = lineaId; }
    public String getGrupo() { return grupo; }
    public void setGrupo(String grupo) { this.grupo = grupo; }
    public List<String> getNombres() { return nombres; }
    public void setNombres(List<String> nombres) { this.nombres = nombres; }
}
