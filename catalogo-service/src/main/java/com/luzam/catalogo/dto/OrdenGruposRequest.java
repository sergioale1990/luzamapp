package com.luzam.catalogo.dto;

import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

import java.util.List;

public class OrdenGruposRequest {

    @NotNull
    private Integer lineaId;

    @NotEmpty
    private List<String> nombres;

    public Integer getLineaId() { return lineaId; }
    public void setLineaId(Integer lineaId) { this.lineaId = lineaId; }
    public List<String> getNombres() { return nombres; }
    public void setNombres(List<String> nombres) { this.nombres = nombres; }
}
