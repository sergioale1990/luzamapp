import React, { useState } from "react";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, cantidad, dinero, hoy, inicioDeAnio, useAccion } from "../../components/Pagina.jsx";

export default function Inventario() {
  const [codigo, setCodigo] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [encontrados, setEncontrados] = useState([]);
  const [desde, setDesde] = useState(inicioDeAnio());
  const [hasta, setHasta] = useState(hoy());
  const [datos, setDatos] = useState(null);
  const accion = useAccion();
  const ruta = () => `/productos/${encodeURIComponent(codigo.trim())}/analisis`;

  const buscar = () =>
    accion.ejecutar(async () => setEncontrados(await analitica.obtener("/productos/buscar", { q: busqueda })));
  const consultar = () =>
    accion.ejecutar(async () => setDatos(await analitica.obtener(ruta(), { desde, hasta })));
  const exportar = () =>
    accion.ejecutar(() => analitica.descargar(ruta(), { desde, hasta, formato: "xlsx" }), "Análisis descargado.");

  return (
    <Pagina titulo="Inventario" descripcion="Análisis histórico: ventas y stock consolidado por producto.">
      <div className="panel">
        <div className="formulario">
          <label className="ancho">Buscar producto (código, código de fábrica o descripción)
            <input value={busqueda} onChange={(e) => setBusqueda(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && busqueda.trim().length > 1 && buscar()} />
          </label>
          <button type="button" className="boton-secundario-accion" onClick={buscar}
            disabled={accion.ocupado || busqueda.trim().length < 2}>Buscar</button>
        </div>
        {encontrados.length > 0 && (
          <div className="tabla-scroll" style={{ maxHeight: 200, marginBottom: 12 }}>
            <table className="tabla-productos">
              <tbody>
                {encontrados.map((p) => (
                  <tr key={p.codigo} style={{ cursor: "pointer" }} onClick={() => { setCodigo(String(p.codigo)); setEncontrados([]); }}>
                    <td>{p.codigo}</td><td>{p.fabrica}</td><td>{p.descripcion}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="formulario">
          <label>Código interno<input value={codigo} onChange={(e) => setCodigo(e.target.value)} /></label>
          <label>Fecha inicial<input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
          <label>Fecha final<input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></label>
        </div>
        <p className="nota">Empresa 98101 · Stock consolidado de todos los almacenes · Solo ventas válidas (91001)</p>
        <div className="botones">
          <button type="button" onClick={consultar} disabled={accion.ocupado || !codigo.trim()}>Consultar</button>
          <button type="button" className="boton-secundario-accion" onClick={exportar} disabled={accion.ocupado || !codigo.trim()}>
            Exportar análisis a Excel
          </button>
        </div>
        <Mensajes accion={accion} />
      </div>

      {datos && (
        <div className="panel">
          <h2>{datos.codigo} · {datos.fabrica} · {datos.descripcion}</h2>
          <div className="indicadores">
            <div className="indicador"><span>Stock inicial</span><strong>{cantidad(datos.stock_inicial)}</strong></div>
            <div className="indicador"><span>Movimiento del período</span><strong>{cantidad(datos.movimiento_periodo)}</strong></div>
            <div className="indicador"><span>Stock final</span><strong>{cantidad(datos.stock_final)}</strong></div>
            <div className="indicador"><span>Stock actual</span><strong>{cantidad(datos.stock_actual)}</strong></div>
            <div className="indicador"><span>Unidades vendidas</span><strong>{cantidad(datos.unidades_vendidas)}</strong></div>
            <div className="indicador"><span>Total vendido Bs</span><strong>{dinero(datos.importe_vendido)}</strong></div>
          </div>
          <p className="nota">{datos.registros} registros de venta entre {datos.desde} y {datos.hasta}.</p>
          <div className="tabla-scroll">
            <table className="tabla-productos">
              <thead>
                <tr><th>Fecha</th><th>Sucursal</th><th>Nº venta</th><th className="num">Cantidad</th>
                  <th className="num">Precio unitario Bs</th><th className="num">Importe Bs</th></tr>
              </thead>
              <tbody>
                {datos.ventas.map((v, i) => (
                  <tr key={i}>
                    <td>{String(v.fecha).slice(0, 10)}</td><td>{v.sucursal}</td><td>{v.venta}</td>
                    <td className="num">{cantidad(v.cantidad)}</td><td className="num">{dinero(v.precio)}</td>
                    <td className="num">{dinero(v.importe)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </Pagina>
  );
}
