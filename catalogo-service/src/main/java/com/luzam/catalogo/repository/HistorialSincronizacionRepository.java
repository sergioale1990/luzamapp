package com.luzam.catalogo.repository;

import com.luzam.catalogo.model.HistorialSincronizacion;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;

public interface HistorialSincronizacionRepository extends JpaRepository<HistorialSincronizacion, Integer> {
    Optional<HistorialSincronizacion> findTopByOrderByInicioDesc();
}
