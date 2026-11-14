package com.luzam.catalogo.controller;

import com.luzam.catalogo.dto.ProductoDTO;
import com.luzam.catalogo.model.Producto;
import com.luzam.catalogo.repository.ProductoRepository;
import com.luzam.catalogo.service.ProductoService;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/productos")
public class ProductoController {

    private final ProductoService productoService;
    private final ProductoRepository productoRepository;

    public ProductoController(ProductoService productoService, ProductoRepository productoRepository) {
        this.productoService = productoService;
        this.productoRepository = productoRepository;
    }

    @GetMapping
    public List<ProductoDTO> listar(@RequestParam Integer lineaId,
                                     @RequestParam(required = false) String q) {
        return productoService.listarPublicadosPorLinea(lineaId, q);
    }

    @PutMapping("/{codigo}/publicar")
    @PreAuthorize("hasRole('ADMIN')")
    public ProductoDTO togglePublicado(@PathVariable String codigo, @RequestParam boolean publicado) {
        // Se devuelve el DTO, nunca la entidad JPA (Producto.linea es LAZY
        // y open-in-view esta en false: devolverla cruda revienta al
        // serializar fuera de la transaccion, el mismo bug ya corregido
        // en ImagenController).
        Producto producto = productoRepository.findById(codigo)
                .orElseThrow(() -> new IllegalArgumentException("Producto no encontrado: " + codigo));
        producto.setPublicado(publicado);
        Producto guardado = productoRepository.save(producto);
        return productoService.aDto(guardado);
    }
}
