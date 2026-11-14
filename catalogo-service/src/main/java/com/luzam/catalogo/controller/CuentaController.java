package com.luzam.catalogo.controller;

import com.luzam.catalogo.dto.CambioPasswordRequest;
import com.luzam.catalogo.service.UsuarioService;
import com.luzam.catalogo.service.UsuarioService.ReglaUsuarioException;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

/** Acciones de cualquier usuario autenticado sobre su propia cuenta. */
@RestController
@RequestMapping("/api/cuenta")
public class CuentaController {

    private final UsuarioService usuarioService;

    public CuentaController(UsuarioService usuarioService) {
        this.usuarioService = usuarioService;
    }

    @PutMapping("/password")
    public ResponseEntity<Void> cambiarPassword(@RequestBody CambioPasswordRequest request,
                                                Authentication authentication) {
        usuarioService.cambiarPasswordPropia(authentication.getName(), request.getActual(), request.getNueva());
        return ResponseEntity.noContent().build();
    }

    @ExceptionHandler(ReglaUsuarioException.class)
    public ResponseEntity<String> reglaIncumplida(ReglaUsuarioException ex) {
        return ResponseEntity.status(ex.getEstado()).body(ex.getMessage());
    }
}
