package com.luzam.catalogo.controller;

import com.luzam.catalogo.dto.ProductoDTO;
import com.luzam.catalogo.dto.PublicarLoteRequest;
import com.luzam.catalogo.service.ProductoService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/admin/productos")
@PreAuthorize("hasRole('ADMIN')")
public class AdminProductoController {

    private final ProductoService productoService;

    public AdminProductoController(ProductoService productoService) {
        this.productoService = productoService;
    }

    /**
     * "publicado" es opcional: sin parametro trae todo, true trae solo lo
     * ya agregado al catalogo, false trae solo lo que aun falta agregar
     * (util para revisar rapido que falta curar despues de sincronizar).
     */
    @GetMapping
    public List<ProductoDTO> listarTodos(@RequestParam Integer lineaId,
                                          @RequestParam(required = false) String q,
                                          @RequestParam(required = false) Boolean publicado) {
        return productoService.listarTodosPorLinea(lineaId, q, publicado);
    }

    /**
     * Publica o despublica varios productos en una sola operacion
     * (seleccion multiple desde el panel admin).
     */
    @PutMapping("/publicar-lote")
    public ResponseEntity<?> publicarLote(@Valid @RequestBody PublicarLoteRequest request) {
        int actualizados = productoService.actualizarPublicadoEnLote(request.getCodigos(), request.isPublicado());
        return ResponseEntity.ok(Map.of("actualizados", actualizados));
    }

    /**
     * Elimina un producto del catalogo propio (no del ERP). Uso previsto:
     * sacar de circulacion productos sin stock. Si vuelve a sincronizarse
     * y el ERP todavia lo trae vigente, se recrea sin publicar.
     */
    @DeleteMapping("/{codigo}")
    public ResponseEntity<?> eliminar(@PathVariable String codigo) {
        try {
            productoService.eliminarProducto(codigo);
            return ResponseEntity.noContent().build();
        } catch (IllegalArgumentException ex) {
            return ResponseEntity.status(404).body(ex.getMessage());
        }
    }
}
