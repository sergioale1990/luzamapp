package com.luzam.sync.controller;

import com.luzam.sync.service.SincronizacionService;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * Endpoint interno, alcanzable solo dentro de la red de Docker
 * (nunca a traves de nginx). catalogo-service es el unico llamador
 * autorizado, mediante un secreto compartido por variable de entorno.
 */
@RestController
public class InternoSincronizacionController {

    private final SincronizacionService sincronizacionService;
    private final String sharedSecret;

    public InternoSincronizacionController(SincronizacionService sincronizacionService,
                                            @Value("${app.internal.shared-secret}") String sharedSecret) {
        this.sincronizacionService = sincronizacionService;
        this.sharedSecret = sharedSecret;
    }

    @PostMapping("/interno/sincronizar")
    public ResponseEntity<?> sincronizar(@RequestHeader("X-Internal-Secret") String secretoRecibido,
                                          @RequestBody(required = false) Map<String, Object> body) {
        if (!sharedSecret.equals(secretoRecibido)) {
            return ResponseEntity.status(HttpStatus.FORBIDDEN).body("Secreto interno invalido.");
        }

        Integer usuarioId = null;
        if (body != null && body.get("usuarioId") != null) {
            usuarioId = ((Number) body.get("usuarioId")).intValue();
        }

        try {
            Map<String, Object> resultado = sincronizacionService.sincronizar(usuarioId);
            return ResponseEntity.ok(resultado);
        } catch (SincronizacionService.SincronizacionEnCursoException ex) {
            return ResponseEntity.status(HttpStatus.CONFLICT).body(ex.getMessage());
        } catch (Exception ex) {
            return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                    .body("Fallo la sincronizacion: " + ex.getMessage());
        }
    }
}
