import React, { useEffect, useState } from "react";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, dinero, hoy, porcentaje, useAccion } from "../../components/Pagina.jsx";

function periodosIniciales() {
  const anio = new Date().getFullYear();
  const resto = hoy().slice(4); // "-MM-DD"
  return [anio - 2, anio - 1, anio].map((a, i) => ({
    year: String(a), start: `${a}-01-01`, end: `${a}${resto === "-02-29" ? "-02-28" : resto}`, rate: "", enabled: i > 0,
  }));
}

// Identifica la consulta: si cambia, hay que volver a consultar antes de exportar.
const firma = (almacen, periodos) =>
  JSON.stringify([almacen, periodos.filter((p) => p.enabled).map((p) => [p.year, p.start, p.end, p.rate])]);

export default function Comparativos() {
  const [almacenes, setAlmacenes] = useState({});
  const [almacen, setAlmacen] = useState("05494");
  const [periodos, setPeriodos] = useState(periodosIniciales);
  const [resultado, setResultado] = useState(null);
  const [firmaConsulta, setFirmaConsulta] = useState("");
  const accion = useAccion();

  useEffect(() => {
    accion.ejecutar(async () => {
      const c = await analitica.obtener("/comparativos/config");
      setAlmacenes(c.almacenes);
      setAlmacen(c.warehouse);
      if (c.periods.length === 3) {
        setPeriodos(c.periods.map((p) => ({ ...p, year: String(p.year), rate: String(p.rate ?? ""), enabled: p.enabled !== false })));
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function cambiar(indice, campo, valor) {
    setPeriodos((actual) => actual.map((p, i) => (i === indice ? { ...p, [campo]: valor } : p)));
  }

  const cuerpo = () => ({ warehouse: almacen, periods: periodos });
  const consultar = () =>
    accion.ejecutar(async () => {
      setResultado(null);
      const datos = await analitica.enviar("/comparativos/consultar", cuerpo());
      setResultado(datos);
      setFirmaConsulta(firma(almacen, periodos));
    });
  const exportar = () =>
    accion.ejecutar(() => analitica.descargarConCuerpo("/comparativos/exportar", cuerpo(), "comparativo_ventas.xlsx"),
      "Comparativo descargado.");
  const clasificar = (id, origin) =>
    accion.ejecutar(async () => {
      await analitica.enviar(`/comparativos/origenes/${encodeURIComponent(id)}`, { origin }, "PUT");
      setResultado((r) => ({ ...r, lineas: r.lineas.map((l) => (l.id === id ? { ...l, origin } : l)) }));
    });

  const vigente = resultado && firmaConsulta === firma(almacen, periodos);
  const clasificado = resultado && resultado.lineas.every((l) => l.origin !== "Sin clasificar");

  return (
    <Pagina titulo="Comparativos" descripcion="Ventas y margen por gestión, conversión USD y top 10 por línea.">
      <div className="panel">
        <div className="formulario">
          <label>Almacén
            <select value={almacen} onChange={(e) => setAlmacen(e.target.value)}>
              {Object.entries(almacenes).map(([codigo, nombre]) => <option key={codigo} value={codigo}>{codigo} — {nombre}</option>)}
            </select>
          </label>
        </div>
        <p className="nota">Dos o tres gestiones. Fechas independientes dentro de cada gestión y tipo de cambio en Bs por USD.</p>
        <table className="tabla-productos" style={{ maxWidth: 720 }}>
          <thead><tr><th>Usar</th><th>Gestión</th><th>Desde</th><th>Hasta</th><th>TC Bs/USD</th></tr></thead>
          <tbody>
            {periodos.map((p, i) => (
              <tr key={i}>
                <td><input type="checkbox" checked={p.enabled} onChange={(e) => cambiar(i, "enabled", e.target.checked)} /></td>
                <td><input style={{ width: 80 }} value={p.year} onChange={(e) => cambiar(i, "year", e.target.value)} /></td>
                <td><input type="date" value={p.start} onChange={(e) => cambiar(i, "start", e.target.value)} /></td>
                <td><input type="date" value={p.end} onChange={(e) => cambiar(i, "end", e.target.value)} /></td>
                <td><input style={{ width: 90 }} value={p.rate} onChange={(e) => cambiar(i, "rate", e.target.value)} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="nota">
          STIHL = líneas 45 + 441. Ventas válidas; costo histórico del kardex. Sin base anterior: +100 %.{"\n"}
          El top 10 se ordena por margen. La clasificación nacional/importada se guarda en el servidor para todos los usuarios.
        </p>
        <div className="botones">
          <button type="button" onClick={consultar} disabled={accion.ocupado}>Consultar y previsualizar</button>
          <button type="button" className="boton-secundario-accion" onClick={exportar}
            disabled={accion.ocupado || !vigente || !clasificado}>Exportar comparativo a Excel</button>
        </div>
        {resultado && !vigente && <p className="alerta">Cambiaste almacén, fechas, gestiones o tipos de cambio: vuelve a consultar antes de exportar.</p>}
        {vigente && !clasificado && <p className="alerta">Clasifica todas las líneas mostradas antes de exportar.</p>}
        <Mensajes accion={accion} />
      </div>

      {resultado && (
        <>
          <div className="panel">
            <h2>Totales por gestión</h2>
            {resultado.sin_ventas.length > 0 && <p className="alerta">Sin ventas válidas en: {resultado.sin_ventas.join(", ")}</p>}
            {resultado.periods.some((p) => p.sales_without_cost > 0) && (
              <div className="alerta">
                Hay ventas sin costo en el kardex. Se cuentan como venta pero no en el margen, así que el margen
                de esas gestiones está subestimado:
                {resultado.periods.filter((p) => p.sales_without_cost > 0).map((p) => (
                  <div key={p.year}>
                    {p.year}: Bs {dinero(p.sales_without_cost)} de Bs {dinero(p.sales)}{" "}
                    {p.sales > 0 && <>({porcentaje(p.sales_without_cost / p.sales, 1)} de la venta) ·{" "}</>}
                    {p.issues.length} {p.issues.length === 1 ? "renglón" : "renglones"}
                  </div>
                ))}
                <details>
                  <summary>Ver cuáles</summary>
                  {resultado.periods.flatMap((p) => p.issues.slice(0, 15).map((i) => (
                    <div key={`${p.year}-${i}`} className="nota">{p.year} · {i}</div>
                  )))}
                </details>
              </div>
            )}
            <table className="tabla-productos">
              <thead>
                <tr><th>Gestión</th><th>Período</th><th className="num">Ventas netas Bs</th><th className="num">Margen Bs</th>
                  <th className="num">TC</th><th className="num">Ventas USD</th><th className="num">Margen USD</th><th className="num">Renglones</th></tr>
              </thead>
              <tbody>
                {resultado.periods.map((p) => (
                  <tr key={p.year}>
                    <td>{p.year}</td><td>{p.start} al {p.end}</td>
                    <td className="num">{dinero(p.sales)}</td><td className="num">{dinero(p.margin)}</td>
                    <td className="num">{p.rate}</td><td className="num">{dinero(p.sales_usd)}</td>
                    <td className="num">{dinero(p.margin_usd)}</td><td className="num">{p.count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="nota">
              Las cifras son netas de devoluciones: las notas de crédito se restan de la venta y del margen de su
              línea, en el mes en que se emitieron.
              {resultado.periods.some((p) => p.returns > 0) && (
                <> Restado en este comparativo:{" "}
                  {resultado.periods.filter((p) => p.returns > 0)
                    .map((p) => `${p.year}: Bs ${dinero(p.returns)}`).join(" · ")}.
                </>
              )}
            </p>
          </div>

          <div className="dos-columnas">
            {resultado.rankings.map((r) => (
              <div className="panel" key={r.year}>
                <h2>{r.year} — Top 10 por margen (Bs)</h2>
                <table className="tabla-productos">
                  <thead><tr><th>#</th><th>Línea</th><th className="num">Margen Bs</th><th className="num">Variación</th></tr></thead>
                  <tbody>
                    {r.lines.map((l) => (
                      <tr key={l.id}>
                        <td>{l.puesto}</td><td>{l.name}</td><td className="num">{dinero(l.margin)}</td>
                        <td className={`num ${l.growth === null ? "" : l.growth >= 0 ? "positivo" : "negativo"}`}>
                          {l.growth === null ? "" : porcentaje(l.growth, 0)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>

          <div className="panel">
            <h2>Origen de las líneas de ambos top 10</h2>
            <table className="tabla-productos" style={{ maxWidth: 520 }}>
              <tbody>
                {resultado.lineas.map((l) => (
                  <tr key={l.id}>
                    <td>{l.id} — {l.name}</td>
                    <td>
                      <select value={l.origin} onChange={(e) => clasificar(l.id, e.target.value)} disabled={accion.ocupado}>
                        <option>Sin clasificar</option><option>Nacional</option><option>Importada</option>
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Pagina>
  );
}
