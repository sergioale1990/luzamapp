import React, { useEffect, useState } from "react";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, cantidad, dinero, hoy, inicioDeAnio, porcentaje, useAccion } from "../../components/Pagina.jsx";
import { Variacion } from "../../components/Graficos.jsx";

const FILAS_RESUMEN = [
  ["Ingreso bruto", "bruto"],
  ["Descuentos", "descuento"],
  ["Venta neta (con IVA)", "neto"],
  ["IVA", "iva"],
  ["Ingreso sin IVA", "ingreso"],
  ["Costo", "costo"],
  ["Margen de contribución", "margen"],
];

function Tabla({ titulo, columnas, filas, vacio }) {
  if (filas.length === 0) return <div className="panel"><h2>{titulo}</h2><p className="nota">{vacio}</p></div>;
  return (
    <div className="panel">
      <h2>{titulo}</h2>
      <div className="tabla-scroll" style={{ maxHeight: 420 }}>
        <table className="tabla-productos">
          <thead>
            <tr>{columnas.map(([t, , num]) => <th key={t} className={num ? "num" : ""}>{t}</th>)}</tr>
          </thead>
          <tbody>
            {filas.map((f, i) => (
              <tr key={i}>
                {columnas.map(([t, valor, num]) => <td key={t} className={num ? "num" : ""}>{valor(f)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

const unAnioAntes = (fecha) => `${Number(fecha.slice(0, 4)) - 1}${fecha.slice(4)}`;

export default function Taller() {
  const [pestana, setPestana] = useState("reporte");
  const [sucursales, setSucursales] = useState({});
  const [elegidas, setElegidas] = useState([]);
  const [desde, setDesde] = useState(inicioDeAnio());
  const [hasta, setHasta] = useState(hoy());
  const [linea, setLinea] = useState("");
  const [datos, setDatos] = useState(null);
  // Comparativo: por defecto, el mismo rango del año pasado contra el de este año.
  const [previo, setPrevio] = useState([unAnioAntes(inicioDeAnio()), unAnioAntes(hoy())]);
  const [comparativo, setComparativo] = useState(null);
  const accion = useAccion();

  useEffect(() => {
    analitica.obtener("/taller/sucursales").then(setSucursales).catch(() => {});
  }, []);

  const filtros = () => ({ desde, hasta, sucursales: elegidas.join(","), linea: linea.trim() });
  const consultar = () =>
    accion.ejecutar(async () => setDatos(await analitica.obtener("/taller", filtros())));
  const exportar = () =>
    accion.ejecutar(() => analitica.descargar("/taller", { ...filtros(), formato: "xlsx" }, "taller.xlsx"),
      "Reporte descargado.");
  const comparar = () =>
    accion.ejecutar(async () => setComparativo(await analitica.obtener("/taller/comparativo",
      { desde_anterior: previo[0], hasta_anterior: previo[1], ...filtros() })));
  const exportarComparativo = () =>
    accion.ejecutar(() => analitica.descargar("/taller/comparativo",
      { desde_anterior: previo[0], hasta_anterior: previo[1], ...filtros(), formato: "xlsx" },
      "taller_comparativo.xlsx"), "Comparativo descargado.");
  const alternar = (codigo) =>
    setElegidas((actual) => (actual.includes(codigo) ? actual.filter((c) => c !== codigo) : [...actual, codigo]));

  const t = datos && datos.total;
  const porMes = datos
    ? datos.por_mes.map((g) => ({ ...g, servicios: datos.por_mes_servicios[g.nombre], repuestos: datos.por_mes_repuestos[g.nombre] }))
    : [];
  const valor = (g, grupo, campo) => dinero((g[grupo] || {})[campo] || 0);

  return (
    <Pagina titulo="Taller" descripcion="Ingresos y margen del taller, producción por técnico y por línea de repuestos. Todo en bolivianos.">
      <div className="pestanas">
        <button type="button" className={pestana === "reporte" ? "activa" : ""} onClick={() => setPestana("reporte")}>
          Reporte del período
        </button>
        <button type="button" className={pestana === "comparativo" ? "activa" : ""} onClick={() => setPestana("comparativo")}>
          Comparativo entre períodos
        </button>
      </div>

      <div className="panel">
        {pestana === "comparativo" && (
          <div className="formulario">
            <label>Período anterior, desde
              <input type="date" value={previo[0]} onChange={(e) => setPrevio([e.target.value, previo[1]])} /></label>
            <label>Período anterior, hasta
              <input type="date" value={previo[1]} onChange={(e) => setPrevio([previo[0], e.target.value])} /></label>
          </div>
        )}
        <div className="formulario">
          <label>{pestana === "comparativo" ? "Período actual, desde" : "Desde"}
            <input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
          <label>{pestana === "comparativo" ? "Período actual, hasta" : "Hasta (incluida)"}
            <input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} /></label>
          {pestana === "reporte" && (
            <label>Línea de repuesto (opcional)
              <input value={linea} onChange={(e) => setLinea(e.target.value)} placeholder="Código, ej. 520" />
            </label>
          )}
        </div>
        <p className="nota">Sucursales del taller (sin marcar ninguna se incluyen todas):</p>
        <div className="botones">
          {Object.entries(sucursales).map(([codigo, nombre]) => (
            <label key={codigo} className="casilla">
              <input type="checkbox" checked={elegidas.includes(codigo)} onChange={() => alternar(codigo)} />
              {nombre}
            </label>
          ))}
        </div>
        <div className="botones">
          <button type="button" onClick={pestana === "reporte" ? consultar : comparar} disabled={accion.ocupado}>
            {pestana === "reporte" ? "Consultar" : "Comparar"}
          </button>
          <button type="button" className="boton-secundario-accion"
            onClick={pestana === "reporte" ? exportar : exportarComparativo} disabled={accion.ocupado}>
            Exportar a Excel
          </button>
        </div>
        <p className="nota">
          Incluye solo facturas vigentes; las anuladas quedan fuera. La mano de obra no tiene costo, así que su
          margen es el ingreso sin IVA. El Excel trae además el detalle renglón por renglón y por cliente.
          {pestana === "reporte"
            ? " Al filtrar por línea solo quedan los repuestos de esa línea."
            : " Una línea que no existía en el período anterior se muestra como +100 %, igual que en el comparativo de gestiones."}
        </p>
        <Mensajes accion={accion} />
      </div>

      {pestana === "reporte" && datos && (
        <>
          <div className="tarjetas-kpi">
            <div className="kpi"><span>Ingreso sin IVA</span><strong>Bs {dinero(t.ingreso)}</strong>
              <small>{datos.facturas} facturas · {datos.clientes} clientes</small></div>
            <div className="kpi"><span>Margen de contribución</span><strong>Bs {dinero(t.margen)}</strong>
              <small>{t.margen_pct === null ? "n.a." : porcentaje(t.margen_pct, 1)} del ingreso</small></div>
            <div className="kpi"><span>Mano de obra</span><strong>Bs {dinero(datos.servicios.ingreso)}</strong>
              <small>margen {dinero(datos.servicios.margen)}</small></div>
            <div className="kpi"><span>Repuestos</span><strong>Bs {dinero(datos.repuestos.ingreso)}</strong>
              <small>costo {dinero(datos.repuestos.costo)} · margen {dinero(datos.repuestos.margen)}</small></div>
          </div>
          {datos.facturas_sin_orden > 0 && (
            <p className="nota">{datos.facturas_sin_orden} de las {datos.facturas} facturas se emitieron sin orden de trabajo.</p>
          )}
          {datos.avisos.length > 0 && (
            <div className="alerta">
              {datos.avisos.slice(0, 5).map((a) => <div key={a}>{a}</div>)}
              {datos.avisos.length > 5 && <div>…y {datos.avisos.length - 5} observaciones más (están en el Excel).</div>}
            </div>
          )}

          <div className="panel">
            <h2>Resumen</h2>
            <table className="tabla-productos" style={{ maxWidth: 680 }}>
              <thead><tr><th>Indicador</th><th className="num">Mano de obra</th><th className="num">Repuestos</th><th className="num">Total</th></tr></thead>
              <tbody>
                {FILAS_RESUMEN.map(([titulo, campo]) => (
                  <tr key={campo}>
                    <td>{titulo}</td>
                    <td className="num">{dinero(datos.servicios[campo])}</td>
                    <td className="num">{dinero(datos.repuestos[campo])}</td>
                    <td className="num">{dinero(t[campo])}</td>
                  </tr>
                ))}
                <tr>
                  <td>% margen sobre ingreso</td>
                  <td className="num">{porcentaje(datos.servicios.margen_pct, 1)}</td>
                  <td className="num">{porcentaje(datos.repuestos.margen_pct, 1)}</td>
                  <td className="num">{porcentaje(t.margen_pct, 1)}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <Tabla titulo="Por mes" vacio="Sin facturación en el período."
            columnas={[["Mes", (g) => g.nombre], ["Ingreso mano de obra", (g) => valor(g, "servicios", "ingreso"), true],
              ["Ingreso repuestos", (g) => valor(g, "repuestos", "ingreso"), true],
              ["Ingreso total", (g) => dinero(g.ingreso), true], ["Margen total", (g) => dinero(g.margen), true],
              ["% margen", (g) => porcentaje(g.margen_pct, 1), true]]}
            filas={porMes} />

          <div className="dos-columnas">
            <Tabla titulo="Por clase de trabajo" vacio="Sin datos."
              columnas={[["Clase", (g) => g.nombre], ["Ingreso", (g) => dinero(g.ingreso), true],
                ["Margen", (g) => dinero(g.margen), true], ["% margen", (g) => porcentaje(g.margen_pct, 1), true]]}
              filas={datos.por_clase} />
            <Tabla titulo="Por sucursal" vacio="Sin datos."
              columnas={[["Sucursal", (g) => g.nombre], ["Ingreso", (g) => dinero(g.ingreso), true],
                ["Margen", (g) => dinero(g.margen), true], ["% margen", (g) => porcentaje(g.margen_pct, 1), true]]}
              filas={datos.por_sucursal} />
          </div>

          <Tabla titulo="Producción por técnico (mano de obra)" vacio="No hay servicios facturados en el período."
            columnas={[["Técnico", (g) => g.nombre], ["Cargo", (g) => g.cargo || ""],
              ["Servicios", (g) => g.renglones, true], ["Ingreso sin IVA", (g) => dinero(g.ingreso), true],
              ["Margen", (g) => dinero(g.margen), true]]}
            filas={datos.por_tecnico} />

          <Tabla titulo="Repuestos por línea" vacio="No hay repuestos facturados en el período."
            columnas={[["Código", (g) => g.linea_id], ["Línea", (g) => g.nombre],
              ["Cantidad", (g) => cantidad(g.cantidad), true], ["Ingreso sin IVA", (g) => dinero(g.ingreso), true],
              ["Costo", (g) => dinero(g.costo), true], ["Margen", (g) => dinero(g.margen), true],
              ["% margen", (g) => porcentaje(g.margen_pct, 1), true]]}
            filas={datos.por_linea} />
        </>
      )}
      {pestana === "comparativo" && comparativo && (
        <>
          <div className="tarjetas-kpi">
            {[["Ingreso sin IVA", "total", "ingreso"], ["Margen de contribución", "total", "margen"],
              ["Mano de obra", "servicios", "ingreso"], ["Repuestos", "repuestos", "ingreso"]].map(([titulo, bloque, campo]) => {
              const r = comparativo.resumen[bloque];
              return (
                <div className="kpi" key={titulo}>
                  <span>{titulo}</span>
                  <strong>Bs {dinero(r.actual[campo])}</strong>
                  <small>
                    <Variacion valor={campo === "ingreso" ? r.variacion_ingreso : r.variacion_margen} />{" "}
                    vs. Bs {dinero(r.anterior[campo])}
                  </small>
                </div>
              );
            })}
          </div>
          <p className="nota">
            {etiquetaPeriodo(comparativo.periodos[0])} ({comparativo.periodos[0].facturas} facturas) frente a{" "}
            {etiquetaPeriodo(comparativo.periodos[1])} ({comparativo.periodos[1].facturas} facturas).
          </p>

          <TablaComparativa titulo="Por línea de repuesto" filas={comparativo.lineas} codigo="linea_id"
            vacio="No hay repuestos facturados en ninguno de los dos períodos." />
          <TablaComparativa titulo="Por clase de trabajo" filas={comparativo.clases}
            vacio="Sin facturación en ninguno de los dos períodos." />
          <TablaComparativa titulo="Por técnico (mano de obra)" filas={comparativo.tecnicos}
            vacio="No hay servicios facturados en ninguno de los dos períodos." />
        </>
      )}
    </Pagina>
  );
}

const etiquetaPeriodo = (p) => `${p.desde} al ${p.hasta}`;

function TablaComparativa({ titulo, filas, codigo, vacio }) {
  if (filas.length === 0) return <div className="panel"><h2>{titulo}</h2><p className="nota">{vacio}</p></div>;
  return (
    <div className="panel">
      <h2>{titulo}</h2>
      <div className="tabla-scroll" style={{ maxHeight: 460 }}>
        <table className="tabla-productos">
          <thead>
            <tr>
              {codigo && <th>Código</th>}
              <th>Concepto</th>
              <th className="num">Ingreso anterior</th><th className="num">Ingreso actual</th><th className="num">Variación</th>
              <th className="num">Margen anterior</th><th className="num">Margen actual</th><th className="num">Variación</th>
              <th className="num">% margen actual</th>
            </tr>
          </thead>
          <tbody>
            {filas.map((g) => (
              <tr key={g.nombre}>
                {codigo && <td>{g[codigo]}</td>}
                <td>{g.nombre}</td>
                <td className="num">{dinero(g.anterior.ingreso)}</td>
                <td className="num">{dinero(g.actual.ingreso)}</td>
                <td className="num"><Variacion valor={g.variacion_ingreso} /></td>
                <td className="num">{dinero(g.anterior.margen)}</td>
                <td className="num">{dinero(g.actual.margen)}</td>
                <td className="num"><Variacion valor={g.variacion_margen} /></td>
                <td className="num">{porcentaje(g.actual.margen_pct, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
