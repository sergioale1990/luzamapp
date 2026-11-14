package com.luzam.catalogo.repository;

import com.luzam.catalogo.model.Rol;
import com.luzam.catalogo.model.Usuario;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface UsuarioRepository extends JpaRepository<Usuario, Integer> {
    Optional<Usuario> findByUsuarioAndActivoTrue(String usuario);

    boolean existsByUsuarioIgnoreCase(String usuario);

    long countByRolAndActivoTrue(Rol rol);

    List<Usuario> findAllByOrderByUsuarioAsc();
}
