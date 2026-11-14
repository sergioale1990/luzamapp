package com.luzam.sync.service;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Repository;

import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.sql.Statement;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

/**
 * Escribe en la base propia del proyecto (catalogo_luzam). Preserva
 * los campos que administra el ADMIN desde la app (publicado, orden,
 * imagen_url): la sincronizacion nunca los sobreescribe.
 */
@Repository
public class CatalogoWriteRepository {

    private final JdbcTemplate db;

    public CatalogoWriteRepository(@Qualifier("catalogoJdbcTemplate") JdbcTemplate catalogoJdbcTemplate) {
        this.db = catalogoJdbcTemplate;
    }

    public Map<String, Integer> obtenerMapeoLineas() {
        Map<String, Integer> mapa = new HashMap<>();
        db.query("SELECT codigo_linea_sistema, linea_id FROM dbo.catalogo_lineas_detalle", rs -> {
            mapa.put(rs.getString("codigo_linea_sistema"), rs.getInt("linea_id"));
        });
        return mapa;
    }

    /**
     * Un unico upsert por producto: datos maestros (descripcion, linea,
     * grupo, subgrupo) y precio/descuento de la lista distribuidor,
     * todo en la misma fila de catalogo_productos. Nunca toca publicado,
     * orden ni imagen_url: esos campos los administra el ADMIN desde la app.
     */
    public void upsertProducto(String codigoProducto, String codigoFabrica, String descripcion, int lineaId,
                                String grupoCodigo, String grupoNombre, String subgrupoCodigo, String subgrupoNombre,
                                BigDecimal precio, BigDecimal descuento, String moneda, int stock) {
        String sql = """
                MERGE dbo.catalogo_productos AS target
                USING (SELECT
                        ? AS codigo_producto, ? AS codigo_fabrica, ? AS descripcion, ? AS linea_id,
                        ? AS grupo_codigo, ? AS grupo_nombre, ? AS subgrupo_codigo, ? AS subgrupo_nombre,
                        ? AS precio, ? AS descuento, ? AS moneda, ? AS stock
                      ) AS source
                ON target.codigo_producto = source.codigo_producto
                WHEN MATCHED THEN
                    UPDATE SET codigo_fabrica = source.codigo_fabrica,
                               descripcion = source.descripcion,
                               linea_id = source.linea_id,
                               grupo_codigo = source.grupo_codigo,
                               grupo_nombre = source.grupo_nombre,
                               subgrupo_codigo = source.subgrupo_codigo,
                               subgrupo_nombre = source.subgrupo_nombre,
                               precio = source.precio,
                               descuento = source.descuento,
                               moneda = source.moneda,
                               stock = source.stock,
                               actualizado_en = SYSUTCDATETIME()
                WHEN NOT MATCHED THEN
                    INSERT (codigo_producto, codigo_fabrica, descripcion, linea_id,
                            grupo_codigo, grupo_nombre, subgrupo_codigo, subgrupo_nombre,
                            precio, descuento, moneda, stock, publicado, orden, actualizado_en)
                    VALUES (source.codigo_producto, source.codigo_fabrica, source.descripcion, source.linea_id,
                            source.grupo_codigo, source.grupo_nombre, source.subgrupo_codigo, source.subgrupo_nombre,
                            source.precio, source.descuento, source.moneda, source.stock, 0, 0, SYSUTCDATETIME());
                """;
        db.update(sql, codigoProducto, codigoFabrica, descripcion, lineaId,
                grupoCodigo, grupoNombre, subgrupoCodigo, subgrupoNombre,
                precio, descuento, moneda, stock);
    }

    public boolean existeSincronizacionEnCurso(int umbralMinutosParaConsiderarColgada) {
        String sql = """
                SELECT COUNT(*) FROM dbo.historial_sincronizacion
                WHERE estado = 'EN_CURSO'
                  AND inicio > DATEADD(MINUTE, -?, SYSUTCDATETIME())
                """;
        Integer total = db.queryForObject(sql, Integer.class, umbralMinutosParaConsiderarColgada);
        return total != null && total > 0;
    }

    public int iniciarHistorial(Integer usuarioId) {
        KeyHolder keyHolder = new GeneratedKeyHolder();
        db.update(connection -> {
            PreparedStatement ps = connection.prepareStatement(
                    "INSERT INTO dbo.historial_sincronizacion (usuario_id, inicio, estado) VALUES (?, ?, 'EN_CURSO')",
                    Statement.RETURN_GENERATED_KEYS);
            ps.setObject(1, usuarioId);
            ps.setObject(2, java.sql.Timestamp.from(Instant.now()));
            return ps;
        }, keyHolder);
        return keyHolder.getKey().intValue();
    }

    public void finalizarHistorial(int id, String estado, int productosLeidos, int productosActualizados, String mensaje) {
        String sql = """
                UPDATE dbo.historial_sincronizacion
                SET fin = ?, estado = ?, productos_leidos = ?, productos_actualizados = ?, mensaje = ?
                WHERE id = ?
                """;
        db.update(sql, java.sql.Timestamp.from(Instant.now()), estado, productosLeidos, productosActualizados, mensaje, id);
    }
}
