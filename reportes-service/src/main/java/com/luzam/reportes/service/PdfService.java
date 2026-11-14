package com.luzam.reportes.service;

import com.luzam.reportes.client.CatalogoClient;
import com.openhtmltopdf.pdfboxout.PdfRendererBuilder;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Service;
import org.thymeleaf.ITemplateEngine;
import org.thymeleaf.context.Context;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
public class PdfService {

    private static final Logger log = LoggerFactory.getLogger(PdfService.class);
    private static final String SIN_GRUPO = "Sin grupo";
    private static final String SIN_SUBGRUPO = "Sin subgrupo";
    private static final String LOGO_CLASSPATH = "branding/logo-luzam.png";

    private final ITemplateEngine templateEngine;
    private final CatalogoClient catalogoClient;
    private final String imagenesDirectorio;
    private final String empresaNombre;
    private final String empresaContacto;
    private final String logoBase64;

    public PdfService(ITemplateEngine templateEngine,
                       CatalogoClient catalogoClient,
                       @Value("${app.imagenes.directorio}") String imagenesDirectorio,
                       @Value("${app.empresa.nombre}") String empresaNombre,
                       @Value("${app.empresa.contacto}") String empresaContacto) {
        this.templateEngine = templateEngine;
        this.catalogoClient = catalogoClient;
        this.imagenesDirectorio = imagenesDirectorio;
        this.empresaNombre = empresaNombre;
        this.empresaContacto = empresaContacto;
        this.logoBase64 = cargarLogoBase64();
    }

    /**
     * El logo se empaqueta dentro del jar (src/main/resources/branding),
     * no en el volumen compartido de imagenes de producto: es un asset
     * fijo de la app, no algo que cambie por sincronizacion. Se
     * pre-codifica una sola vez a base64 al arrancar el servicio y se
     * embebe directo en el HTML como data URI, asi el renderizador de PDF
     * no depende de resolver una ruta de archivo para el logo.
     */
    private String cargarLogoBase64() {
        try (var in = new ClassPathResource(LOGO_CLASSPATH).getInputStream()) {
            return Base64.getEncoder().encodeToString(in.readAllBytes());
        } catch (Exception ex) {
            log.warn("No se pudo cargar el logo de la empresa ({}), el PDF se generara sin el.", LOGO_CLASSPATH, ex);
            return null;
        }
    }

    public byte[] generarPdfDeLinea(Integer lineaId, String bearerToken) throws Exception {
        Map<String, Object> linea = catalogoClient.obtenerLinea(lineaId, bearerToken);
        List<Map<String, Object>> productos = catalogoClient.obtenerProductos(lineaId, bearerToken);
        Map<String, Object> ordenCatalogo = obtenerOrdenCatalogoSeguro(lineaId, bearerToken);

        List<Map<String, Object>> grupos = agruparPorGrupoYSubgrupo(productos, ordenCatalogo);

        Context context = new Context();
        context.setVariable("empresaNombre", empresaNombre);
        context.setVariable("empresaContacto", empresaContacto);
        context.setVariable("logoBase64", logoBase64);
        context.setVariable("lineaNombre", linea.get("nombre"));
        context.setVariable("fechaGeneracion",
                LocalDateTime.now().format(DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm")));
        context.setVariable("grupos", grupos);

        String html = templateEngine.process("lista-precios", context);

        try (ByteArrayOutputStream salida = new ByteArrayOutputStream()) {
            PdfRendererBuilder builder = new PdfRendererBuilder();
            builder.useFastMode();
            builder.withHtmlContent(html, "file:///" + imagenesDirectorio + "/");
            builder.toStream(salida);
            builder.run();
            return salida.toByteArray();
        }
    }

    /**
     * Si por lo que sea no se puede pedir el orden guardado (catalogo-service
     * caido, endpoint nuevo todavia no desplegado, etc.), el PDF se sigue
     * generando igual, solo que ordenado alfabeticamente como antes: no
     * tiene sentido que una falla ahi tumbe la generacion del PDF entero.
     */
    private Map<String, Object> obtenerOrdenCatalogoSeguro(Integer lineaId, String bearerToken) {
        try {
            Map<String, Object> orden = catalogoClient.obtenerOrdenCatalogo(lineaId, bearerToken);
            return orden != null ? orden : Map.of();
        } catch (Exception ex) {
            log.warn("No se pudo obtener el orden de grupos/subgrupos, se usa orden alfabetico.", ex);
            return Map.of();
        }
    }

    /**
     * Arma la estructura anidada grupo -> subgrupo -> productos que la
     * plantilla necesita para imprimir los encabezados. Grupo y subgrupo
     * del ERP son independientes de la línea. El orden es el que definió
     * el admin desde el panel (arrastrando); si un grupo o subgrupo
     * todavía no tiene orden guardado, se ordena alfabéticamente entre
     * los demás sin orden y queda antes que cualquiera que sí lo tenga
     * (así un grupo nuevo tras sincronizar no aparece perdido al final ni
     * se cuela antes de uno que el admin ya acomodó a propósito). Los
     * productos sin clasificar ("Sin grupo"/"Sin subgrupo") siempre
     * quedan al final, sin importar el orden guardado.
     */
    private List<Map<String, Object>> agruparPorGrupoYSubgrupo(List<Map<String, Object>> productos,
                                                                Map<String, Object> ordenCatalogo) {
        Map<String, Map<String, List<Map<String, Object>>>> porGrupo = new LinkedHashMap<>();

        for (Map<String, Object> p : productos) {
            String grupo = textoOr(p, "grupoNombre", SIN_GRUPO);
            String subgrupo = textoOr(p, "subgrupoNombre", SIN_SUBGRUPO);

            porGrupo
                    .computeIfAbsent(grupo, g -> new LinkedHashMap<>())
                    .computeIfAbsent(subgrupo, s -> new ArrayList<>())
                    .add(mapearProducto(p));
        }

        Map<String, Integer> ordenGrupos = comoMapaDeEnteros(ordenCatalogo.get("grupos"));
        @SuppressWarnings("unchecked")
        Map<String, Object> subgruposPorGrupoRaw = (Map<String, Object>) ordenCatalogo.getOrDefault("subgrupos", Map.of());

        List<Map<String, Object>> resultado = new ArrayList<>();
        porGrupo.keySet().stream()
                .sorted(comparadorConOrdenGuardado(ordenGrupos))
                .forEach(nombreGrupo -> {
                    Map<String, List<Map<String, Object>>> subgrupos = porGrupo.get(nombreGrupo);
                    Map<String, Integer> ordenSubgrupos = comoMapaDeEnteros(subgruposPorGrupoRaw.get(nombreGrupo));

                    List<Map<String, Object>> subgruposOrdenados = new ArrayList<>();
                    subgrupos.keySet().stream()
                            .sorted(comparadorConOrdenGuardado(ordenSubgrupos))
                            .forEach(nombreSubgrupo -> subgruposOrdenados.add(Map.of(
                                    "nombre", nombreSubgrupo,
                                    "productos", subgrupos.get(nombreSubgrupo)
                            )));

                    resultado.add(Map.of(
                            "nombre", nombreGrupo,
                            "subgrupos", subgruposOrdenados
                    ));
                });

        return resultado;
    }

    private Comparator<String> comparadorConOrdenGuardado(Map<String, Integer> ordenGuardado) {
        // Importante: el tipo del parametro del lambda va explicito acá
        // ((String nombre), no solo nombre) porque Comparator.comparing
        // tiene DOS parametros de tipo (T y U); sin esto, o sin un
        // "target type" claro, el compilador no puede inferirlos y hay
        // que evitar el error de escribir un unico type witness (<String>)
        // como se habia hecho antes, que no compila (requiere los 2).
        return Comparator
                .comparing((String nombre) -> SIN_GRUPO.equals(nombre) || SIN_SUBGRUPO.equals(nombre))
                .thenComparing(nombre -> ordenGuardado.getOrDefault(nombre, Integer.MAX_VALUE))
                .thenComparing(String::compareToIgnoreCase);
    }

    @SuppressWarnings("unchecked")
    private Map<String, Integer> comoMapaDeEnteros(Object valor) {
        if (!(valor instanceof Map)) {
            return Map.of();
        }
        Map<String, Object> mapa = (Map<String, Object>) valor;
        Map<String, Integer> resultado = new LinkedHashMap<>();
        mapa.forEach((clave, numero) -> {
            if (numero instanceof Number n) {
                resultado.put(clave, n.intValue());
            }
        });
        return resultado;
    }

    private Map<String, Object> mapearProducto(Map<String, Object> p) {
        String imagenUrl = (String) p.get("imagenUrl");
        String imagenFileUri = "";
        if (imagenUrl != null && !imagenUrl.isBlank()) {
            String nombreArchivo = imagenUrl.substring(imagenUrl.lastIndexOf('/') + 1);
            File archivo = new File(imagenesDirectorio, nombreArchivo);
            if (archivo.exists()) {
                imagenFileUri = archivo.toURI().toString();
            }
        }

        // precio/descuento se dejan como numero (o null) sin convertir a
        // String aca: la plantilla los formatea con #numbers.formatDecimal
        // para garantizar siempre 2 decimales. Antes se guardaban como texto
        // via toString(), lo que mostraba "4968.1" en vez de "4968.10"
        // porque el catalogo-service deserializa el JSON generico a Double,
        // y Double.toString() no conserva ceros de cola.
        Map<String, Object> fila = new LinkedHashMap<>();
        fila.put("codigoFabrica", textoOr(p, "codigoFabrica", ""));
        fila.put("descripcion", textoOr(p, "descripcion", ""));
        fila.put("precio", p.get("precio"));
        fila.put("descuento", p.get("descuento"));
        // No se muestra al lado del precio (ver nota de moneda en la
        // cabecera), pero se conserva para que la plantilla marque con una
        // alerta cualquier producto cuyo precio no haya llegado en USD
        // (por ejemplo, datos de prueba o una carga con codigo de moneda
        // distinto al 90102 esperado).
        fila.put("moneda", textoOr(p, "moneda", ""));
        fila.put("imagenUri", imagenFileUri);
        return fila;
    }

    private String textoOr(Map<String, Object> mapa, String clave, String valorPorDefecto) {
        Object valor = mapa.get(clave);
        if (valor == null) return valorPorDefecto;
        String texto = valor.toString();
        return texto.isBlank() ? valorPorDefecto : texto;
    }
}
