package com.luzam.catalogo.dto;

public class CambioPasswordRequest {
    /** Contrasena actual: solo se exige cuando el usuario cambia la suya. */
    private String actual;
    private String nueva;

    public String getActual() { return actual; }
    public void setActual(String actual) { this.actual = actual; }
    public String getNueva() { return nueva; }
    public void setNueva(String nueva) { this.nueva = nueva; }
}
