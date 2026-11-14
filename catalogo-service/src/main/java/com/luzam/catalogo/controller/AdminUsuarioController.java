package com.luzam.catalogo.controller;

import com.luzam.catalogo.dto.CambioPasswordRequest;
import com.luzam.catalogo.dto.UsuarioDTO;
import com.luzam.catalogo.dto.UsuarioRequest;
import com.luzam.catalogo.service.UsuarioService;
import com.luzam.catalogo.service.UsuarioService.ReglaUsuarioException;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/** Alta y mantenimiento de usuarios. Exclusivo del rol ADMIN. */
@RestController
@RequestMapping("/api/admin/usuarios")
@PreAuthorize("hasRole('ADMIN')")
public class AdminUsuarioController {

    private final UsuarioService usuarioService;

    public AdminUsuarioController(UsuarioService usuarioService) {
        this.usuarioService = usuarioService;
    }

    @GetMapping
    public List<UsuarioDTO> listar() {
        return usuarioService.listar();
    }

    @PostMapping
    public ResponseEntity<UsuarioDTO> crear(@RequestBody UsuarioRequest request) {
        return ResponseEntity.status(201).body(usuarioService.crear(request));
    }

    @PutMapping("/{id}")
    public UsuarioDTO actualizar(@PathVariable Integer id, @RequestBody UsuarioRequest request,
                                 Authentication authentication) {
        return usuarioService.actualizar(id, request, authentication.getName());
    }

    @PutMapping("/{id}/password")
    public ResponseEntity<Void> restablecerPassword(@PathVariable Integer id,
                                                    @RequestBody CambioPasswordRequest request) {
        usuarioService.restablecerPassword(id, request.getNueva());
        return ResponseEntity.noContent().build();
    }

    @ExceptionHandler(ReglaUsuarioException.class)
    public ResponseEntity<String> reglaIncumplida(ReglaUsuarioException ex) {
        return ResponseEntity.status(ex.getEstado()).body(ex.getMessage());
    }
}
