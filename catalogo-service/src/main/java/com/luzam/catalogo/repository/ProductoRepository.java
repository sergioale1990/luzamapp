package com.luzam.catalogo.repository;

import com.luzam.catalogo.model.Producto;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Collection;
import java.util.List;

public interface ProductoRepository extends JpaRepository<Producto, String> {

    List<Producto> findByLinea_IdAndPublicadoTrueOrderByOrdenAsc(Integer lineaId);

    @Query("""
           SELECT p FROM Producto p
           WHERE p.linea.id = :lineaId
             AND p.publicado = true
             AND (LOWER(p.descripcion) LIKE LOWER(CONCAT('%', :texto, '%'))
                  OR LOWER(p.codigoFabrica) LIKE LOWER(CONCAT('%', :texto, '%')))
           ORDER BY p.orden ASC
           """)
    List<Producto> buscarPublicados(@Param("lineaId") Integer lineaId, @Param("texto") String texto);

    // Igual que buscarPublicados, pero para el panel admin: por defecto no
    // filtra por publicado, porque ahi se decide justamente que publicar.
    // El parametro "publicado" es opcional (puede venir null): permite que
    // el admin filtre "todos", "solo agregados" o "solo aun no agregados
    // al catalogo" con la misma consulta, sin duplicar logica.
    @Query("""
           SELECT p FROM Producto p
           WHERE p.linea.id = :lineaId
             AND (:publicado IS NULL OR p.publicado = :publicado)
             AND (:texto IS NULL OR :texto = ''
                  OR LOWER(p.descripcion) LIKE LOWER(CONCAT('%', :texto, '%'))
                  OR LOWER(p.codigoFabrica) LIKE LOWER(CONCAT('%', :texto, '%')))
           ORDER BY p.orden ASC
           """)
    List<Producto> buscarTodos(@Param("lineaId") Integer lineaId, @Param("texto") String texto,
                                @Param("publicado") Boolean publicado);

    // Actualizacion en lote: evita cargar y guardar de a un producto por
    // vez cuando el admin selecciona decenas o cientos a la vez.
    @Modifying
    @Query("UPDATE Producto p SET p.publicado = :publicado WHERE p.codigoProducto IN :codigos")
    int actualizarPublicadoEnLote(@Param("codigos") Collection<String> codigos, @Param("publicado") boolean publicado);

    // Para la pantalla de "orden de grupos/subgrupos en el PDF": solo
    // interesan los grupos/subgrupos que realmente estan en uso, no
    // valores viejos que ya no tiene ningun producto. Scoped por linea:
    // el orden ahora se define por linea, asi que solo tiene sentido
    // listar los grupos/subgrupos que aparecen EN ESA linea. Ademas solo
    // de productos publicado=true (agregados al catalogo): no tiene
    // sentido dejar reordenar una categoria que todavia no se decidio
    // publicar, ni que aparezca en el PDF (que tampoco los incluye).
    @Query("SELECT DISTINCT p.grupoNombre FROM Producto p WHERE p.linea.id = :lineaId AND p.publicado = true AND p.grupoNombre IS NOT NULL")
    List<String> listarGruposDistintos(@Param("lineaId") Integer lineaId);

    @Query("SELECT DISTINCT p.subgrupoNombre FROM Producto p WHERE p.linea.id = :lineaId AND p.publicado = true AND p.grupoNombre = :grupoNombre AND p.subgrupoNombre IS NOT NULL")
    List<String> listarSubgruposDistintos(@Param("lineaId") Integer lineaId, @Param("grupoNombre") String grupoNombre);
}
