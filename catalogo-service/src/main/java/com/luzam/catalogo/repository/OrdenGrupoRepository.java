package com.luzam.catalogo.repository;

import com.luzam.catalogo.model.OrdenGrupo;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface OrdenGrupoRepository extends JpaRepository<OrdenGrupo, Integer> {
    List<OrdenGrupo> findByLineaId(Integer lineaId);
    Optional<OrdenGrupo> findByLineaIdAndGrupoNombre(Integer lineaId, String grupoNombre);
}
