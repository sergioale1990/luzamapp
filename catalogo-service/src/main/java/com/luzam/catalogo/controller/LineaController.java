package com.luzam.catalogo.controller;

import com.luzam.catalogo.dto.LineaDTO;
import com.luzam.catalogo.repository.LineaRepository;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/lineas")
public class LineaController {

    private final LineaRepository lineaRepository;

    public LineaController(LineaRepository lineaRepository) {
        this.lineaRepository = lineaRepository;
    }

    @GetMapping
    public List<LineaDTO> listar() {
        return lineaRepository.findByActivaTrueOrderByOrdenAsc().stream()
                .map(l -> new LineaDTO(l.getId(), l.getNombre(), l.getLogoOpcional()))
                .toList();
    }
}
