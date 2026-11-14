package com.luzam.reportes.client;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.util.List;
import java.util.Map;

@Component
public class CatalogoClient {

    private final RestClient restClient;

    public CatalogoClient(@Value("${app.catalogo-service.url}") String baseUrl) {
        this.restClient = RestClient.builder().baseUrl(baseUrl).build();
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> obtenerLinea(Integer lineaId, String bearerToken) {
        List<Map<String, Object>> lineas = restClient.get()
                .uri("/api/lineas")
                .header("Authorization", bearerToken)
                .retrieve()
                .body(List.class);

        return lineas.stream()
                .filter(l -> lineaId.equals(((Number) l.get("id")).intValue()))
                .findFirst()
                .orElseThrow(() -> new IllegalArgumentException("Linea no encontrada: " + lineaId));
    }

    @SuppressWarnings("unchecked")
    public List<Map<String, Object>> obtenerProductos(Integer lineaId, String bearerToken) {
        return restClient.get()
                .uri(uriBuilder -> uriBuilder.path("/api/productos").queryParam("lineaId", lineaId).build())
                .header("Authorization", bearerToken)
                .retrieve()
                .body(List.class);
    }

    /**
     * Orden manual de grupos/subgrupos definido desde la vista de catalogo
     * (ver OrdenCatalogoService en catalogo-service). Es especifico de cada
     * linea, por eso recibe lineaId. Una sola llamada por PDF generado, no
     * una por grupo, para no multiplicar pedidos HTTP.
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> obtenerOrdenCatalogo(Integer lineaId, String bearerToken) {
        return restClient.get()
                .uri(uriBuilder -> uriBuilder.path("/api/orden/todo").queryParam("lineaId", lineaId).build())
                .header("Authorization", bearerToken)
                .retrieve()
                .body(Map.class);
    }
}
