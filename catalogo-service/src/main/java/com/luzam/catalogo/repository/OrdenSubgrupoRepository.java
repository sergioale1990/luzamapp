package com.luzam.catalogo.repository;

import com.luzam.catalogo.model.OrdenSubgrupo;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface OrdenSubgrupoRepository extends JpaRepository<OrdenSubgrupo, Integer> {
    List<OrdenSubgrupo> findByLineaId(Integer lineaId);
    List<OrdenSubgrupo> findByLineaIdAndGrupoNombre(Integer lineaId, String grupoNombre);
    Optional<OrdenSubgrupo> findByLineaIdAndGrupoNombreAndSubgrupoNombre(
            Integer lineaId, String grupoNombre, String subgrupoNombre);
}
