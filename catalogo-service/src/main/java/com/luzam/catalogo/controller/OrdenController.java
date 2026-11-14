package com.luzam.catalogo.controller;

import com.luzam.catalogo.service.OrdenCatalogoService;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/**
 * Lectura del orden de grupos/subgrupos: accesible para ADMIN, VENTAS y GERENCIA
 * (igual que /api/productos), porque reportes-service lo consulta con el
 * token del usuario que dispara la generacion del PDF, sea quien sea.
 * Guardar un orden nuevo (PUT) es exclusivo de ADMIN, ver AdminOrdenController.
 *
 * El orden es especifico de cada linea (no global), por eso todos los
 * endpoints reciben lineaId.
 */
@RestController
@RequestMapping("/api/orden")
public class OrdenController {

    private final OrdenCatalogoService ordenCatalogoService;

    public OrdenController(OrdenCatalogoService ordenCatalogoService) {
        this.ordenCatalogoService = ordenCatalogoService;
    }

    @GetMapping("/grupos")
    public List<Map<String, Object>> listarGrupos(@RequestParam Integer lineaId) {
        return ordenCatalogoService.listarGruposConOrden(lineaId);
    }

    @GetMapping("/subgrupos")
    public List<Map<String, Object>> listarSubgrupos(@RequestParam Integer lineaId, @RequestParam String grupo) {
        return ordenCatalogoService.listarSubgruposConOrden(lineaId, grupo);
    }

    /**
     * Usado por reportes-service: todo el orden guardado de una linea en
     * una sola llamada, para no tener que pedir subgrupo por subgrupo al
     * armar cada PDF.
     */
    @GetMapping("/todo")
    public Map<String, Object> obtenerTodo(@RequestParam Integer lineaId) {
        return ordenCatalogoService.obtenerOrdenCompleto(lineaId);
    }
}
