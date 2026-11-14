package com.luzam.sync.service;

import com.luzam.sync.model.ProductoErp;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Map;

/**
 * Unico componente del sistema que consulta el ERP, y lo hace
 * exclusivamente a traves de una vista de solo lectura.
 */
@Repository
public class ErpRepository {

    // Codigos de moneda del ERP (vtdlmone) traducidos a algo legible.
    // Por ahora el negocio solo usa dolares (90102); se deja el mapa
    // preparado para agregar mas monedas sin tocar el resto del codigo.
    private static final Map<String, String> MONEDAS = Map.of(
            "90102", "USD"
    );

    private final JdbcTemplate erpJdbcTemplate;
    private final String vistaPrecios;

    public ErpRepository(@Qualifier("erpJdbcTemplate") JdbcTemplate erpJdbcTemplate,
                          @Value("${app.datasource.erp.vista-precios}") String vistaPrecios) {
        this.erpJdbcTemplate = erpJdbcTemplate;
        this.vistaPrecios = vistaPrecios;
    }

    public List<ProductoErp> obtenerProductosAutorizados() {
        String sql = "SELECT codigo_producto, codigo_fabrica, descripcion, codigo_linea, "
                + "codigo_grupo, nombre_grupo, codigo_subgrupo, nombre_subgrupo, "
                + "precio, descuento, moneda, stock_disponible FROM " + vistaPrecios;

        return erpJdbcTemplate.query(sql, (rs, rowNum) -> new ProductoErp(
                rs.getString("codigo_producto"),
                rs.getString("codigo_fabrica"),
                rs.getString("descripcion"),
                rs.getString("codigo_linea"),
                rs.getString("codigo_grupo"),
                rs.getString("nombre_grupo"),
                rs.getString("codigo_subgrupo"),
                rs.getString("nombre_subgrupo"),
                rs.getBigDecimal("precio"),
                rs.getBigDecimal("descuento"),
                traducirMoneda(rs.getString("moneda")),
                rs.getInt("stock_disponible")
        ));
    }

    private String traducirMoneda(String codigoMoneda) {
        if (codigoMoneda == null) return null;
        String codigo = codigoMoneda.trim();
        return MONEDAS.getOrDefault(codigo, codigo);
    }
}
