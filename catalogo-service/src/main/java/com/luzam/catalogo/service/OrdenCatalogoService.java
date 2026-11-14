package com.luzam.catalogo.service;

import com.luzam.catalogo.model.OrdenGrupo;
import com.luzam.catalogo.model.OrdenSubgrupo;
import com.luzam.catalogo.repository.OrdenGrupoRepository;
import com.luzam.catalogo.repository.OrdenSubgrupoRepository;
import com.luzam.catalogo.repository.ProductoRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Maneja el orden manual (no alfabetico) en que grupos y subgrupos se
 * imprimen en el PDF exportado. El orden es especifico de cada linea (no
 * global): cada linea puede tener un "fuerte" distinto que conviene
 * mostrar primero, por eso todo aqui recibe lineaId.
 */
@Service
public class OrdenCatalogoService {

    private final ProductoRepository productoRepository;
    private final OrdenGrupoRepository ordenGrupoRepository;
    private final OrdenSubgrupoRepository ordenSubgrupoRepository;

    public OrdenCatalogoService(ProductoRepository productoRepository,
                                 OrdenGrupoRepository ordenGrupoRepository,
                                 OrdenSubgrupoRepository ordenSubgrupoRepository) {
        this.productoRepository = productoRepository;
        this.ordenGrupoRepository = ordenGrupoRepository;
        this.ordenSubgrupoRepository = ordenSubgrupoRepository;
    }

    /**
     * Grupos actualmente en uso dentro de una linea (tienen al menos un
     * producto en esa linea), con su orden guardado si existe. Los que
     * todavia no tienen orden asignado quedan al final, ordenados
     * alfabeticamente entre si, para que aparezcan igual que antes hasta
     * que el admin los reordene.
     */
    public List<Map<String, Object>> listarGruposConOrden(Integer lineaId) {
        Map<String, Integer> ordenGuardado = new LinkedHashMap<>();
        ordenGrupoRepository.findByLineaId(lineaId).forEach(o -> ordenGuardado.put(o.getGrupoNombre(), o.getOrden()));

        List<String> nombres = productoRepository.listarGruposDistintos(lineaId);
        return ordenarYMapear(nombres, ordenGuardado);
    }

    public List<Map<String, Object>> listarSubgruposConOrden(Integer lineaId, String grupoNombre) {
        Map<String, Integer> ordenGuardado = new LinkedHashMap<>();
        ordenSubgrupoRepository.findByLineaIdAndGrupoNombre(lineaId, grupoNombre)
                .forEach(o -> ordenGuardado.put(o.getSubgrupoNombre(), o.getOrden()));

        List<String> nombres = productoRepository.listarSubgruposDistintos(lineaId, grupoNombre);
        return ordenarYMapear(nombres, ordenGuardado);
    }

    private List<Map<String, Object>> ordenarYMapear(List<String> nombres, Map<String, Integer> ordenGuardado) {
        Comparator<String> comparador = Comparator
                .comparing((String n) -> ordenGuardado.getOrDefault(n, Integer.MAX_VALUE))
                .thenComparing(String::compareToIgnoreCase);

        return nombres.stream()
                .sorted(comparador)
                .map(n -> {
                    Map<String, Object> fila = new LinkedHashMap<>();
                    fila.put("nombre", n);
                    fila.put("orden", ordenGuardado.get(n));
                    return fila;
                })
                .toList();
    }

    /**
     * Devuelve todo el orden guardado de una linea en un solo mapa, pensado
     * para que reportes-service lo pida una unica vez por PDF generado (en
     * vez de una llamada por cada grupo). Estructura:
     * { "grupos": {"Bombas": 0, ...}, "subgrupos": {"Bombas": {"Bomba periferica": 0, ...}} }
     */
    public Map<String, Object> obtenerOrdenCompleto(Integer lineaId) {
        Map<String, Integer> grupos = new LinkedHashMap<>();
        ordenGrupoRepository.findByLineaId(lineaId).forEach(o -> grupos.put(o.getGrupoNombre(), o.getOrden()));

        Map<String, Map<String, Integer>> subgrupos = new LinkedHashMap<>();
        ordenSubgrupoRepository.findByLineaId(lineaId).forEach(o ->
                subgrupos.computeIfAbsent(o.getGrupoNombre(), g -> new LinkedHashMap<>())
                        .put(o.getSubgrupoNombre(), o.getOrden()));

        Map<String, Object> resultado = new LinkedHashMap<>();
        resultado.put("grupos", grupos);
        resultado.put("subgrupos", subgrupos);
        return resultado;
    }

    /**
     * Guarda el orden de grupos de una linea: la posicion de cada nombre
     * en la lista recibida (desde el drag-and-drop de la vista de catalogo)
     * es su nuevo "orden". Upsert manual porque la clave logica es
     * linea+nombre, no el id.
     */
    @Transactional
    public void guardarOrdenGrupos(Integer lineaId, List<String> nombresEnOrden) {
        for (int i = 0; i < nombresEnOrden.size(); i++) {
            String nombre = nombresEnOrden.get(i);
            OrdenGrupo orden = ordenGrupoRepository.findByLineaIdAndGrupoNombre(lineaId, nombre)
                    .orElseGet(OrdenGrupo::new);
            orden.setLineaId(lineaId);
            orden.setGrupoNombre(nombre);
            orden.setOrden(i);
            ordenGrupoRepository.save(orden);
        }
    }

    @Transactional
    public void guardarOrdenSubgrupos(Integer lineaId, String grupoNombre, List<String> nombresEnOrden) {
        for (int i = 0; i < nombresEnOrden.size(); i++) {
            String nombre = nombresEnOrden.get(i);
            OrdenSubgrupo orden = ordenSubgrupoRepository
                    .findByLineaIdAndGrupoNombreAndSubgrupoNombre(lineaId, grupoNombre, nombre)
                    .orElseGet(OrdenSubgrupo::new);
            orden.setLineaId(lineaId);
            orden.setGrupoNombre(grupoNombre);
            orden.setSubgrupoNombre(nombre);
            orden.setOrden(i);
            ordenSubgrupoRepository.save(orden);
        }
    }
}
