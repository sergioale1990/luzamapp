import React, { useEffect, useState } from "react";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, dinero, hoy, inicioDeMes, porcentaje, useAccion } from "../../components/Pagina.jsx";

const PESTANAS = ["Por línea", "Ranking clientes", "Clientes por línea", "Todos los distribuidores"];

export default function Distribuidores() {
  const [sistema, setSistema] = useState({ almacenes: {}, base: "" });
  const [desde, setDesde] = useState(inicioDeMes());
  const [hasta, setHasta] = useState(hoy());
  const [almacen, setAlmacen] = useState("TODOS");
  const [linea, setLinea] = useState("");
  const [reporte, setReporte] = useState(null);
  const [padron, setPadron] = useState(null);
  const [consultado, setConsultado] = useState("");
  const [pestana, setPestana] = useState(0);
  const accion = useAccion();

  useEffect(() => {
    analitica.obtener("/sistema").then(setSistema).catch(() => {});
  }, []);

  const filtros = () => ({ desde, hasta, almacen, linea: linea.trim() });
  const consultar = () =>
    accion.ejecutar(async () => {
      setReporte(null);
      const datos = await analitica.obtener("/distribuidores/ventas", filtros());
      setReporte(datos);
      setPadron(datos.directory);
      setConsultado(JSON.stringify(filtros()));
      setPestana(0);
    });
  const cargarPadron = () =>
    accion.ejecutar(async () => {
      const datos = await analitica.obtener("/distribuidores/padron");
      setPadron(datos.directory);
      setPestana(3);
    });
  const exportar = () =>
    accion.ejecutar(() => analitica.descargar("/distribuidores/ventas", { ...filtros(), formato: "xlsx" }), "Reporte descargado.");
  const exportarPadron = () =>
    accion.ejecutar(() => analitica.descargar("/distribuidores/padron", { formato: "xlsx" }), "Lista descargada.");
  const vigente = reporte && consultado === JSON.stringify(filtros());

  return (
    <Pagina titulo="Distribuidores" descripcion="Ventas a clientes con lista 2 y su participación en las ventas totales.">
      <div className="panel">
        <p className="nota">Base: {sistema.base} · Solo lectura · Distribuidor = lista 2 asignada actualmente.</p>
        <div className="formulario">
          <label>Desde<input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
          <label>Hasta (incluida)<input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></label>
          <label>Línea opcional (código)<input value={linea} onChange={(e) => setLinea(e.target.value)} /></label>
          <label>Almacén
            <select value={almacen} onChange={(e) => setAlmacen(e.target.value)}>
              <option value="TODOS">TODOS — Almacenes de ventas</option>
              {Object.entries(sistema.almacenes).map(([codigo, nombre]) => <option key={codigo} value={codigo}>{codigo} — {nombre}</option>)}
            </select>
          </label>
        </div>
        <div className="botones">
          <button type="button" onClick={consultar} disabled={accion.ocupado}>Consultar ventas</button>
          <button type="button" className="boton-secundario-accion" onClick={cargarPadron} disabled={accion.ocupado}>
            Cargar todos los distribuidores
          </button>
          <button type="button" className="boton-secundario-accion" onClick={exportar} disabled={accion.ocupado || !vigente}>
            Exportar reporte Excel
          </button>
          <button type="button" className="boton-secundario-accion" onClick={exportarPadron} disabled={accion.ocupado}>
            Exportar lista de distribuidores
          </button>
        </div>
        {reporte && !vigente && <p className="alerta">Cambiaste los filtros: vuelve a consultar antes de exportar el reporte.</p>}
        <Mensajes accion={accion} />
      </div>

      {reporte && (
        <div className="indicadores">
          <div className="indicador"><span>Ventas totales Bs</span><strong>{dinero(reporte.total)}</strong></div>
          <div className="indicador"><span>A distribuidores Bs</span><strong>{dinero(reporte.distributor_sales)}</strong></div>
          <div className="indicador"><span>Participación</span><strong>{porcentaje(reporte.share)}</strong></div>
          <div className="indicador"><span>Otros clientes Bs</span><strong>{dinero(reporte.other_sales)}</strong></div>
          <div className="indicador"><span>Distribuidores con ventas</span><strong>{reporte.ranking.length} / {reporte.directory.length}</strong></div>
        </div>
      )}

      {(reporte || padron) && (
        <div className="panel">
          <div className="pestanas">
            {PESTANAS.map((nombre, i) => (
              <button key={nombre} type="button" className={pestana === i ? "activa" : ""} onClick={() => setPestana(i)}
                disabled={i < 3 && !reporte}>{nombre}</button>
            ))}
          </div>
          <div className="tabla-scroll">
            {pestana === 0 && reporte && (
              <table className="tabla-productos">
                <thead><tr><th>Código</th><th>Línea</th><th className="num">Total Bs</th><th className="num">Distribuidores Bs</th>
                  <th className="num">Otros clientes Bs</th><th className="num">Participación</th></tr></thead>
                <tbody>{reporte.lines.map((r) => (
                  <tr key={r.id}><td>{r.id}</td><td>{r.name}</td><td className="num">{dinero(r.total)}</td>
                    <td className="num">{dinero(r.distributor_sales)}</td><td className="num">{dinero(r.other_sales)}</td>
                    <td className="num">{porcentaje(r.share)}</td></tr>))}</tbody>
              </table>
            )}
            {pestana === 1 && reporte && (
              <table className="tabla-productos">
                <thead><tr><th>Código</th><th>Distribuidor</th><th className="num">Compras Bs</th>
                  <th className="num">% ventas totales</th><th className="num">% ventas a distribuidores</th></tr></thead>
                <tbody>{reporte.ranking.map((r) => (
                  <tr key={r.id}><td>{r.id}</td><td>{r.name}</td><td className="num">{dinero(r.sales)}</td>
                    <td className="num">{porcentaje(r.share)}</td><td className="num">{porcentaje(r.distributor_share)}</td></tr>))}</tbody>
              </table>
            )}
            {pestana === 2 && reporte && (
              <table className="tabla-productos">
                <thead><tr><th>Línea</th><th>Cliente</th><th>Distribuidor</th><th className="num">Compras Bs</th>
                  <th className="num">% total línea</th></tr></thead>
                <tbody>{reporte.pairs.map((r) => (
                  <tr key={`${r.line_id}-${r.customer_id}`}><td>{r.line_name}</td><td>{r.customer_id}</td><td>{r.customer_name}</td>
                    <td className="num">{dinero(r.sales)}</td><td className="num">{porcentaje(r.line_share)}</td></tr>))}</tbody>
              </table>
            )}
            {pestana === 3 && padron && (
              <table className="tabla-productos">
                <thead><tr><th>Código</th><th>Nombre</th><th>Estado cliente</th><th>Lista asignada</th></tr></thead>
                <tbody>{padron.map((r) => (
                  <tr key={r.id}><td>{r.id}</td><td>{r.name}</td><td>{r.status === "91001" ? "Activo" : r.status}</td><td>2</td></tr>))}</tbody>
              </table>
            )}
          </div>
          {pestana === 3 && padron && <p className="nota">{padron.length} clientes con lista 2 asignada. Incluye quienes no compraron.</p>}
        </div>
      )}
    </Pagina>
  );
}
