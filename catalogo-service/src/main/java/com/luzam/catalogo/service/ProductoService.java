package com.luzam.catalogo.service;

import com.luzam.catalogo.dto.ProductoDTO;
import com.luzam.catalogo.model.Producto;
import com.luzam.catalogo.repository.ProductoRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Collection;
import java.util.List;

@Service
public class ProductoService {

    private final ProductoRepository productoRepository;
    private final ImagenService imagenService;

    public ProductoService(ProductoRepository productoRepository, ImagenService imagenService) {
        this.productoRepository = productoRepository;
        this.imagenService = imagenService;
    }

    public List<ProductoDTO> listarPublicadosPorLinea(Integer lineaId, String textoBusqueda) {
        List<Producto> productos = (textoBusqueda == null || textoBusqueda.isBlank())
                ? productoRepository.findByLinea_IdAndPublicadoTrueOrderByOrdenAsc(lineaId)
                : productoRepository.buscarPublicados(lineaId, textoBusqueda.trim());

        return productos.stream().map(this::aDto).toList();
    }

    /**
     * Listado del panel admin. "publicado" es opcional: null = todos,
     * true = solo agregados al catalogo, false = solo los que aun no se
     * agregaron (util para el admin cuando quiere revisar que le falta
     * curar despues de una sincronizacion).
     */
    public List<ProductoDTO> listarTodosPorLinea(Integer lineaId, String textoBusqueda, Boolean publicado) {
        String texto = (textoBusqueda == null || textoBusqueda.isBlank()) ? null : textoBusqueda.trim();
        List<Producto> productos = productoRepository.buscarTodos(lineaId, texto, publicado);
        return productos.stream().map(this::aDto).toList();
    }

    /**
     * Publica o despublica varios productos de una vez (seleccion multiple
     * desde el panel admin). Una sola sentencia UPDATE, no un save por
     * producto: importante con lineas de cientos de items recien sincronizados.
     */
    @Transactional
    public int actualizarPublicadoEnLote(Collection<String> codigos, boolean publicado) {
        if (codigos == null || codigos.isEmpty()) {
            return 0;
        }
        return productoRepository.actualizarPublicadoEnLote(codigos, publicado);
    }

    /**
     * Elimina un producto del catalogo propio (no del ERP). Pensado para
     * cuando ya no queda stock y se decide sacarlo de circulacion; si se
     * vuelve a sincronizar mas adelante y el ERP todavia lo trae vigente,
     * se vuelve a crear (sin publicar, como cualquier producto nuevo).
     * Tambien borra el archivo de imagen asociado, si tenia uno.
     */
    @Transactional
    public void eliminarProducto(String codigo) {
        Producto producto = productoRepository.findById(codigo)
                .orElseThrow(() -> new IllegalArgumentException("Producto no encontrado: " + codigo));
        imagenService.eliminarArchivoSiExiste(producto.getImagenUrl());
        productoRepository.delete(producto);
    }

    /**
     * Publica (visible desde afuera) porque ImagenController tambien
     * necesita convertir la entidad a DTO despues de subir una imagen,
     * para no devolver nunca la entidad JPA cruda en una respuesta HTTP
     * (ver nota en ImagenController sobre el bug de LazyInitializationException).
     */
    public ProductoDTO aDto(Producto producto) {
        return new ProductoDTO(
                producto.getCodigoProducto(),
                producto.getCodigoFabrica(),
                producto.getDescripcion(),
                producto.getGrupoNombre(),
                producto.getSubgrupoNombre(),
                producto.isPublicado(),
                producto.getImagenUrl(),
                producto.getPrecio(),
                producto.getMoneda(),
                producto.getDescuento(),
                producto.getStock(),
                producto.getActualizadoEn()
        );
    }
}
