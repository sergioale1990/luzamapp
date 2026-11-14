package com.luzam.catalogo.repository;

import com.luzam.catalogo.model.Linea;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface LineaRepository extends JpaRepository<Linea, Integer> {
    List<Linea> findByActivaTrueOrderByOrdenAsc();
}
