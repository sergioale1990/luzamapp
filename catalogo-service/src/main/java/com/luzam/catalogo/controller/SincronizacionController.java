package com.luzam.catalogo.controller;

import com.luzam.catalogo.dto.SincronizacionEstadoDTO;
import com.luzam.catalogo.model.HistorialSincronizacion;
import com.luzam.catalogo.model.Usuario;
import com.luzam.catalogo.repository.HistorialSincronizacionRepository;
import com.luzam.catalogo.repository.UsuarioRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;

import java.util.Map;

@RestController
@RequestMapping("/api/sincronizacion")
public class SincronizacionController {

    private final RestClient syncServiceClient;
    private final HistorialSincronizacionRepository historialRepository;
    private final UsuarioRepository usuarioRepository;
    private final String sharedSecret;

    public SincronizacionController(RestClient syncServiceClient,
                                     HistorialSincronizacionRepository historialRepository,
                                     UsuarioRepository usuarioRepository,
                                     @Value("${app.sync-service.shared-secret}") String sharedSecret) {
        this.syncServiceClient = syncServiceClient;
        this.historialRepository = historialRepository;
        this.usuarioRepository = usuarioRepository;
        this.sharedSecret = sharedSecret;
    }

    /**
     * Dispara la sincronización manual. Solo ADMIN (ver SecurityConfig).
     * catalogo-service es la única puerta de entrada del frontend; el
     * llamado real al ERP ocurre en sync-service, que nunca se expone
     * fuera de la red interna de Docker.
     */
    @PostMapping
    @PreAuthorize("hasRole('ADMIN')")
    public ResponseEntity<?> sincronizar(Authentication authentication) {
        String usuario = authentication.getName();
        Usuario u = usuarioRepository.findByUsuarioAndActivoTrue(usuario).orElse(null);
        Integer usuarioId = u != null ? u.getId() : null;

        try {
            Map<?, ?> respuesta = syncServiceClient.post()
                    .uri("/interno/sincronizar")
                    .header("X-Internal-Secret", sharedSecret)
                    .body(Map.of("usuarioId", usuarioId))
                    .retrieve()
                    .body(Map.class);
            return ResponseEntity.ok(respuesta);
        } catch (Exception ex) {
            return ResponseEntity.status(HttpStatus.CONFLICT)
                    .body("No se pudo iniciar la sincronización: " + ex.getMessage());
        }
    }

    @GetMapping("/estado")
    public ResponseEntity<SincronizacionEstadoDTO> estado() {
        HistorialSincronizacion h = historialRepository.findTopByOrderByInicioDesc().orElse(null);
        if (h == null) {
            return ResponseEntity.ok(new SincronizacionEstadoDTO("SIN_DATOS", null, null, null, null, null));
        }
        return ResponseEntity.ok(new SincronizacionEstadoDTO(
                h.getEstado(), h.getInicio(), h.getFin(),
                h.getProductosLeidos(), h.getProductosActualizados(), h.getMensaje()));
    }
}
