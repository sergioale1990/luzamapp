package com.luzam.catalogo.dto;

import jakarta.validation.constraints.NotEmpty;

import java.util.List;

public class PublicarLoteRequest {

    @NotEmpty
    private List<String> codigos;

    private boolean publicado;

    public List<String> getCodigos() { return codigos; }
    public void setCodigos(List<String> codigos) { this.codigos = codigos; }
    public boolean isPublicado() { return publicado; }
    public void setPublicado(boolean publicado) { this.publicado = publicado; }
}
