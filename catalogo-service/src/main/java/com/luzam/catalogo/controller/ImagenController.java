package com.luzam.catalogo.controller;

import com.luzam.catalogo.model.Producto;
import com.luzam.catalogo.service.ImagenService;
import com.luzam.catalogo.service.ProductoService;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;

@RestController
@RequestMapping("/api/productos")
public class ImagenController {

    private final ImagenService imagenService;
    private final ProductoService productoService;

    public ImagenController(ImagenService imagenService, ProductoService productoService) {
        this.imagenService = imagenService;
        this.productoService = productoService;
    }

    @PostMapping(value = "/{codigo}/imagen", consumes = "multipart/form-data")
    @PreAuthorize("hasRole('ADMIN')")
    public ResponseEntity<?> subirImagen(@PathVariable String codigo, @RequestParam("archivo") MultipartFile archivo) {
        try {
            Producto producto = imagenService.asociarImagen(codigo, archivo);
            // Importante: nunca devolver la entidad JPA cruda. "linea" es
            // FetchType.LAZY y open-in-view esta en false, asi que Jackson
            // revienta con LazyInitializationException al serializarla fuera
            // de la transaccion. Eso disparaba un forward interno a /error,
            // que (al no estar en permitAll) el filtro de seguridad
            // interceptaba sin contexto de autenticacion y respondia 401 -
            // el navegador terminaba mandando al usuario de nuevo al login
            // aunque la imagen ya se habia guardado bien. Convertir a DTO
            // evita el problema de raiz.
            return ResponseEntity.ok(productoService.aDto(producto));
        } catch (IllegalArgumentException ex) {
            return ResponseEntity.badRequest().body(ex.getMessage());
        } catch (IOException ex) {
            return ResponseEntity.internalServerError().body("No se pudo guardar la imagen.");
        }
    }
}
