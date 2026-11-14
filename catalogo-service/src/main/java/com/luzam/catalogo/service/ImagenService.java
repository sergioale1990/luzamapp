package com.luzam.catalogo.service;

import com.luzam.catalogo.model.Producto;
import com.luzam.catalogo.repository.ProductoRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;
import java.util.UUID;

@Service
public class ImagenService {

    private static final List<String> TIPOS_PERMITIDOS = List.of("image/jpeg", "image/png");

    private final ProductoRepository productoRepository;
    private final String directorio;
    private final long tamanoMaximoBytes;

    public ImagenService(ProductoRepository productoRepository,
                          @Value("${app.imagenes.directorio}") String directorio,
                          @Value("${app.imagenes.tamano-maximo-bytes}") long tamanoMaximoBytes) {
        this.productoRepository = productoRepository;
        this.directorio = directorio;
        this.tamanoMaximoBytes = tamanoMaximoBytes;
    }

    public Producto asociarImagen(String codigoProducto, MultipartFile archivo) throws IOException {
        Producto producto = productoRepository.findById(codigoProducto)
                .orElseThrow(() -> new IllegalArgumentException("Producto no encontrado: " + codigoProducto));

        if (!TIPOS_PERMITIDOS.contains(archivo.getContentType())) {
            throw new IllegalArgumentException("Formato de imagen no permitido. Use JPG o PNG.");
        }
        if (archivo.getSize() > tamanoMaximoBytes) {
            throw new IllegalArgumentException("La imagen supera el tamaño máximo permitido (2 MB).");
        }

        Path carpeta = Path.of(directorio);
        Files.createDirectories(carpeta);

        String extension = archivo.getContentType().equals("image/png") ? "png" : "jpg";
        String nombreArchivo = codigoProducto + "-" + UUID.randomUUID() + "." + extension;
        Path destino = carpeta.resolve(nombreArchivo);

        Files.copy(archivo.getInputStream(), destino, StandardCopyOption.REPLACE_EXISTING);

        producto.setImagenUrl("/imagenes/" + nombreArchivo);
        return productoRepository.save(producto);
    }

    /**
     * Borra el archivo de imagen del disco (usado al eliminar un producto,
     * para no dejar archivos huerfanos en el volumen compartido). No
     * lanza excepcion si el archivo no existe o no se puede borrar: la
     * eliminacion del producto no debe fallar por esto.
     */
    public void eliminarArchivoSiExiste(String imagenUrl) {
        if (imagenUrl == null || imagenUrl.isBlank()) return;
        try {
            String nombreArchivo = imagenUrl.substring(imagenUrl.lastIndexOf('/') + 1);
            Files.deleteIfExists(Path.of(directorio, nombreArchivo));
        } catch (IOException ignored) {
            // No es critico: el producto igual se elimina de la base.
        }
    }
}
