package com.luzam.catalogo.controller;

import com.luzam.catalogo.dto.OrdenGruposRequest;
import com.luzam.catalogo.dto.OrdenSubgruposRequest;
import com.luzam.catalogo.service.OrdenCatalogoService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/admin/orden")
@PreAuthorize("hasRole('ADMIN')")
public class AdminOrdenController {

    private final OrdenCatalogoService ordenCatalogoService;

    public AdminOrdenController(OrdenCatalogoService ordenCatalogoService) {
        this.ordenCatalogoService = ordenCatalogoService;
    }

    @PutMapping("/grupos")
    public ResponseEntity<?> guardarOrdenGrupos(@Valid @RequestBody OrdenGruposRequest request) {
        ordenCatalogoService.guardarOrdenGrupos(request.getLineaId(), request.getNombres());
        return ResponseEntity.noContent().build();
    }

    @PutMapping("/subgrupos")
    public ResponseEntity<?> guardarOrdenSubgrupos(@Valid @RequestBody OrdenSubgruposRequest request) {
        ordenCatalogoService.guardarOrdenSubgrupos(request.getLineaId(), request.getGrupo(), request.getNombres());
        return ResponseEntity.noContent().build();
    }
}
