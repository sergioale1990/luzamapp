package com.luzam.sync.service;

import com.luzam.sync.model.ProductoErp;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.List;
import java.util.Map;
import java.util.concurrent.locks.ReentrantLock;

@Service
public class SincronizacionService {

    private static final Logger log = LoggerFactory.getLogger(SincronizacionService.class);
    private static final int UMBRAL_MINUTOS_COLGADA = 10;

    private final ErpRepository erpRepository;
    private final CatalogoWriteRepository catalogoRepository;
    private final TransactionTemplate transactionTemplate;
    private final int reintentos;
    private final long esperaInicialMs;

    // Lock en memoria como primera barrera (rapida); la verificacion real
    // y persistente contra reinicios vive en historial_sincronizacion.
    private final ReentrantLock lockMemoria = new ReentrantLock();

    public SincronizacionService(ErpRepository erpRepository,
                                  CatalogoWriteRepository catalogoRepository,
                                  PlatformTransactionManager catalogoTransactionManager,
                                  @Value("${app.sincronizacion.reintentos}") int reintentos,
                                  @Value("${app.sincronizacion.espera-inicial-ms}") long esperaInicialMs) {
        this.erpRepository = erpRepository;
        this.catalogoRepository = catalogoRepository;
        this.transactionTemplate = new TransactionTemplate(catalogoTransactionManager);
        this.reintentos = reintentos;
        this.esperaInicialMs = esperaInicialMs;
    }

    public Map<String, Object> sincronizar(Integer usuarioId) {
        if (!lockMemoria.tryLock()) {
            throw new SincronizacionEnCursoException("Ya hay una sincronización en curso en este proceso.");
        }
        try {
            if (catalogoRepository.existeSincronizacionEnCurso(UMBRAL_MINUTOS_COLGADA)) {
                throw new SincronizacionEnCursoException(
                        "Ya hay una sincronización en curso o no se cerró correctamente hace menos de "
                                + UMBRAL_MINUTOS_COLGADA + " minutos.");
            }

            int historialId = catalogoRepository.iniciarHistorial(usuarioId);
            try {
                List<ProductoErp> productos = consultarErpConReintentos();
                int actualizados = aplicarEnTransaccion(productos);

                catalogoRepository.finalizarHistorial(historialId, "OK", productos.size(), actualizados,
                        "Sincronización completada correctamente.");

                return Map.of(
                        "estado", "OK",
                        "productosLeidos", productos.size(),
                        "productosActualizados", actualizados
                );
            } catch (Exception ex) {
                log.error("Fallo la sincronizacion. Se conserva la ultima lista valida.", ex);
                catalogoRepository.finalizarHistorial(historialId, "ERROR", 0, 0, ex.getMessage());
                throw ex;
            }
        } finally {
            lockMemoria.unlock();
        }
    }

    private List<ProductoErp> consultarErpConReintentos() {
        long espera = esperaInicialMs;
        Exception ultimaFalla = null;

        for (int intento = 1; intento <= reintentos; intento++) {
            try {
                return erpRepository.obtenerProductosAutorizados();
            } catch (Exception ex) {
                ultimaFalla = ex;
                log.warn("Intento {} de {} fallo al consultar el ERP: {}", intento, reintentos, ex.getMessage());
                if (intento < reintentos) {
                    try {
                        Thread.sleep(espera);
                    } catch (InterruptedException ie) {
                        Thread.currentThread().interrupt();
                    }
                    espera *= 2;
                }
            }
        }
        throw new RuntimeException("No se pudo consultar el ERP tras " + reintentos + " intentos", ultimaFalla);
    }

    private int aplicarEnTransaccion(List<ProductoErp> productos) {
        return transactionTemplate.execute(status -> {
            Map<String, Integer> mapeoLineas = catalogoRepository.obtenerMapeoLineas();
            int actualizados = 0;

            for (ProductoErp p : productos) {
                Integer lineaId = mapeoLineas.get(p.getCodigoLineaSistema());
                if (lineaId == null) {
                    log.warn("Codigo de linea '{}' no mapeado en catalogo_lineas_detalle. Se omite producto {}.",
                            p.getCodigoLineaSistema(), p.getCodigoProducto());
                    continue;
                }
                catalogoRepository.upsertProducto(p.getCodigoProducto(), p.getCodigoFabrica(), p.getDescripcion(), lineaId,
                        p.getGrupoCodigo(), p.getGrupoNombre(), p.getSubgrupoCodigo(), p.getSubgrupoNombre(),
                        p.getPrecio(), p.getDescuento(), p.getMoneda(), p.getStock());
                actualizados++;
            }
            return actualizados;
        });
    }

    public static class SincronizacionEnCursoException extends RuntimeException {
        public SincronizacionEnCursoException(String mensaje) {
            super(mensaje);
        }
    }
}
