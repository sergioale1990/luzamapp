import React, { useState } from "react";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, cantidad, hoy, inicioDeAnio, useAccion } from "../../components/Pagina.jsx";

const COLUMNAS = [
  ["codigoInt", "Cód. interno"], ["codigoFabrica", "Cód. fábrica"], ["descripcion", "Descripción"],
  ["ventasTarija", "Vend. Tarija"], ["ventasSucre", "Vend. Sucre"], ["ventasLaPaz", "Vend. La Paz"],
  ["ventasTaller", "Vend. Taller"], ["comprasTotales", "Compras"], ["StockAlmacenTarija", "Stock Dep. Tarija"],
  ["StockShowRoom", "Stock Showroom"], ["StockSucre", "Stock Sucre"], ["StockLaPaz", "Stock La Paz"],
  ["StockTallerAstra", "Stock Taller"], ["StockSantaCruz", "Stock Santa Cruz"],
];

export default function Reportes() {
  const [linea, setLinea] = useState("");
  const [desde, setDesde] = useState(inicioDeAnio());
  const [hasta, setHasta] = useState(hoy());
  const [filas, setFilas] = useState(null);
  const porLinea = useAccion();
  const detalle = useAccion();

  const consultar = () =>
    porLinea.ejecutar(async () => {
      const datos = await analitica.obtener("/reportes/linea", { linea, desde });
      setFilas(datos.filas);
    });
  const exportar = () =>
    porLinea.ejecutar(() => analitica.descargar("/reportes/linea", { linea, desde, formato: "xlsx" }), "Reporte descargado.");
  const exportarDetalle = () =>
    detalle.ejecutar(() => analitica.descargar("/reportes/detalle-ventas", { desde, hasta }), "Detalle descargado.");

  return (
    <Pagina titulo="Reportes" descripcion="Exportación de ventas por línea o período.">
      <div className="panel">
        <h2>Reporte por línea</h2>
        <div className="formulario">
          <label>Código de línea<input value={linea} onChange={(e) => setLinea(e.target.value)} /></label>
          <label>Desde<input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
        </div>
        <div className="botones">
          <button type="button" onClick={consultar} disabled={porLinea.ocupado || !linea.trim()}>Consultar</button>
          <button type="button" className="boton-secundario-accion" onClick={exportar} disabled={porLinea.ocupado || !linea.trim()}>
            Exportar a Excel
          </button>
        </div>
        <Mensajes accion={porLinea} />
        {filas && (
          <>
            <p className="nota">{filas.length} productos con movimientos desde la fecha indicada.</p>
            <div className="tabla-scroll">
              <table className="tabla-productos">
                <thead>
                  <tr>{COLUMNAS.map(([clave, titulo], i) => <th key={clave} className={i > 2 ? "num" : ""}>{titulo}</th>)}</tr>
                </thead>
                <tbody>
                  {filas.map((f) => (
                    <tr key={f.codigoInt}>
                      {COLUMNAS.map(([clave], i) => (
                        <td key={clave} className={i > 2 ? "num" : ""}>{i > 2 ? cantidad(f[clave]) : f[clave]}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      <div className="panel">
        <h2>Detalle de ventas</h2>
        <div className="formulario">
          <label>Desde<input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
          <label>Hasta<input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></label>
        </div>
        <div className="botones">
          <button type="button" onClick={exportarDetalle} disabled={detalle.ocupado}>Exportar detalle de ventas</button>
        </div>
        <p className="nota">Empresa 98101 · Solo ventas válidas (91001). Un período largo genera un archivo grande.</p>
        <Mensajes accion={detalle} />
      </div>
    </Pagina>
  );
}
