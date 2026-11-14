import React, { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, dinero, porcentaje, useAccion } from "../../components/Pagina.jsx";
import { BarrasH, COLORES, LineaMensual, Variacion, compacto, etiquetaMes } from "../../components/Graficos.jsx";

const ICONOS = { CONSOLIDADO: "✓", POR_FORTALECER: "↑", EN_RIESGO: "!", SIN_COMPRAS: "–" };
const NOMBRES = { CONSOLIDADO: "Consolidado", POR_FORTALECER: "Por fortalecer", EN_RIESGO: "En riesgo", SIN_COMPRAS: "Sin compras" };
const SERIES = [
  { clave: "ventas", nombre: "Ventas", color: COLORES.ventas },
  { clave: "margen", nombre: "Margen de contribución", color: COLORES.margen },
  { clave: "ventas_anterior", nombre: "Ventas, mismo mes del año anterior", color: COLORES.anterior, punteada: true },
];
const SERIES_FICHA = SERIES.slice(0, 2);
const NOMBRE_SUCURSAL = { TARIJA: "Tarija", SUCRE: "Sucre", "LA PAZ": "La Paz" };

function mesActual() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}
function restarMeses(mes, n) {
  const total = Number(mes.slice(0, 4)) * 12 + Number(mes.slice(5, 7)) - 1 - n;
  return `${Math.floor(total / 12)}-${String((total % 12) + 1).padStart(2, "0")}`;
}
const ATAJOS = {
  "Este año": () => [`${mesActual().slice(0, 4)}-01`, mesActual()],
  "Últimos 12 meses": () => [restarMeses(mesActual(), 12), restarMeses(mesActual(), 1)],
  "Año anterior": () => { const a = Number(mesActual().slice(0, 4)) - 1; return [`${a}-01`, `${a}-12`]; },
};

function Insignia({ segmento }) {
  return <span className="insignia"><i className={`seg-${segmento}`}>{ICONOS[segmento]}</i>{NOMBRES[segmento]}</span>;
}

function detalleGrupo(g) {
  const margen = g.margen_pct === null ? "sin costo" : `margen ${porcentaje(g.margen_pct, 1)}`;
  return `${margen} · ${g.con_compra}/${g.distribuidores} compran`;
}
const tituloGrupo = (g) =>
  `Ventas Bs ${dinero(g.ventas)} · Margen Bs ${dinero(g.margen)} · Año anterior Bs ${dinero(g.ventas_anterior)} · ${g.en_riesgo} en riesgo`;

function Ficha({ codigo, desde, hasta, cerrar }) {
  const [ficha, setFicha] = useState(null);
  const accion = useAccion();
  useEffect(() => {
    setFicha(null);
    accion.ejecutar(async () => setFicha(await analitica.obtener(`/distribuidores/tablero/${codigo}`, { desde, hasta })));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [codigo, desde, hasta]);
  const filas = (lista) => lista.map((g) => ({
    nombre: NOMBRE_SUCURSAL[g.nombre] || g.nombre, valor: g.ventas,
    detalle: `${porcentaje(g.participacion, 0)} · margen ${g.margen_pct === null ? "n.a." : porcentaje(g.margen_pct, 1)}`,
    titulo: `Ventas Bs ${dinero(g.ventas)} · Margen Bs ${dinero(g.margen)}`,
  }));
  return (
    <div className="ficha">
      <header>
        <div>
          <h3>{ficha ? `${ficha.distribuidor.nombre} (${ficha.distribuidor.codigo})` : "Cargando ficha…"}</h3>
          {ficha && (
            <span className="sub">
              {ficha.distribuidor.ciudad} · Asesor: {ficha.distribuidor.asesor} · Sucursal {NOMBRE_SUCURSAL[ficha.distribuidor.sucursal]}
              {ficha.distribuidor.observacion ? ` · ${ficha.distribuidor.observacion}` : ""}
            </span>
          )}
        </div>
        <button type="button" className="boton-secundario-accion" onClick={cerrar}>Cerrar ficha</button>
      </header>
      <Mensajes accion={accion} />
      {ficha && (
        <>
          <LineaMensual datos={ficha.serie} series={SERIES_FICHA} alto={200} />
          <div className="tres-columnas" style={{ marginTop: 12 }}>
            <div><h2>Qué líneas compra</h2><BarrasH filas={filas(ficha.lineas.slice(0, 8))} /></div>
            <div><h2>Quién le vendió</h2><BarrasH filas={filas(ficha.vendedores)} color={COLORES.margen} /></div>
            <div><h2>En qué sucursal compró</h2><BarrasH filas={filas(ficha.sucursales)} color={COLORES.anterior} /></div>
          </div>
        </>
      )}
    </div>
  );
}

const COLUMNAS = [
  ["nombre", "Distribuidor", false], ["segmento", "Situación", false], ["ventas", "Ventas período", true],
  ["variacion", "vs. año anterior", true], ["margen", "Margen Bs", true], ["margen_pct", "Margen %", true],
  ["ventas_12m", "Ventas 12 meses", true], ["ultima_compra", "Última compra", false],
];

export default function TableroDistribuidores() {
  const [periodo, setPeriodo] = useState(ATAJOS["Este año"]());
  const [filtros, setFiltros] = useState({ sucursal: "", asesor: "", ciudad: "" });
  const [datos, setDatos] = useState(null);
  const [segmento, setSegmento] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [orden, setOrden] = useState(["ventas", -1]);
  const [abierto, setAbierto] = useState(null);
  const accion = useAccion();
  const [desde, hasta] = periodo;

  useEffect(() => {
    if (!desde || !hasta) return;
    accion.ejecutar(async () => setDatos(await analitica.obtener("/distribuidores/tablero", { desde, hasta, ...filtros })));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [desde, hasta, filtros.sucursal, filtros.asesor, filtros.ciudad]);

  const cambiarFiltro = (campo, valor) => setFiltros((f) => ({ ...f, [campo]: f[campo] === valor ? "" : valor }));
  const atajoActivo = Object.entries(ATAJOS).find(([, f]) => f().join() === periodo.join());

  const tabla = useMemo(() => {
    if (!datos) return [];
    const texto = busqueda.trim().toLowerCase();
    const [campo, sentido] = orden;
    return datos.distribuidores
      .filter((d) => (!segmento || d.segmento === segmento)
        && (!texto || `${d.nombre} ${d.codigo} ${d.ciudad} ${d.asesor}`.toLowerCase().includes(texto)))
      .sort((a, b) => {
        const [x, y] = [a[campo], b[campo]];
        if (x === y) return a.nombre.localeCompare(b.nombre);
        if (x === null || x === undefined) return 1;   // sin dato siempre al final
        if (y === null || y === undefined) return -1;
        return (typeof x === "string" ? x.localeCompare(y) : x - y) * sentido;
      });
  }, [datos, segmento, busqueda, orden]);

  const i = datos && datos.indicadores;
  const carga = datos && datos.carga;
  const sinDatos = carga && !carga.ultima_correcta;
  const grupo = (lista, nombres) => lista.map((g) => ({
    nombre: (nombres && nombres[g.nombre]) || g.nombre, clave: g.nombre, valor: g.ventas,
    detalle: detalleGrupo(g), titulo: tituloGrupo(g),
  }));

  return (
    <Pagina titulo="Tablero de distribuidores"
      descripcion="A quién fortalecer, quién está consolidado y a quién se está perdiendo. Ventas en Bs con IVA; margen sin IVA.">
      <div className="filtros-tablero">
        <div className="atajos">
          {Object.keys(ATAJOS).map((nombre) => (
            <button key={nombre} type="button" className={atajoActivo && atajoActivo[0] === nombre ? "activa" : ""}
              onClick={() => setPeriodo(ATAJOS[nombre]())}>{nombre}</button>
          ))}
        </div>
        <label>Desde<input type="month" value={desde} max={hasta} onChange={(e) => setPeriodo([e.target.value, hasta])} /></label>
        <label>Hasta<input type="month" value={hasta} min={desde} max={mesActual()} onChange={(e) => setPeriodo([desde, e.target.value])} /></label>
        <label>Sucursal
          <select value={filtros.sucursal} onChange={(e) => setFiltros({ ...filtros, sucursal: e.target.value, asesor: "" })}>
            <option value="">Todas</option>
            {datos && datos.filtros.sucursales.map((s) => <option key={s} value={s}>{NOMBRE_SUCURSAL[s] || s}</option>)}
          </select>
        </label>
        <label>Asesor
          <select value={filtros.asesor} onChange={(e) => setFiltros({ ...filtros, asesor: e.target.value })}>
            <option value="">Todos</option>
            {datos && datos.filtros.asesores.filter(([, s]) => !filtros.sucursal || s === filtros.sucursal)
              .map(([nombre]) => <option key={nombre} value={nombre}>{nombre}</option>)}
          </select>
        </label>
        <label>Ciudad del distribuidor
          <select value={filtros.ciudad} onChange={(e) => setFiltros({ ...filtros, ciudad: e.target.value })}>
            <option value="">Todas</option>
            {datos && datos.filtros.ciudades.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
      </div>

      {carga && (
        <p className={`estado-datos ${sinDatos || (carga.ultima && carga.ultima.estado === "ERROR") ? "alerta-datos" : ""}`}>
          {sinDatos
            ? (carga.en_curso ? "Se está cargando el historial de ventas desde el ERP por primera vez. Vuelve en unos minutos." : "Todavía no se cargaron ventas desde el ERP.")
            : `Datos del ERP al ${carga.ultima_correcta.fin.replace("T", " ").slice(0, 16)}. Se actualizan cada noche.`}
          {!sinDatos && carga.ultima.estado === "ERROR" && ` La última actualización falló (${carga.ultima.mensaje}); se muestran los datos anteriores.`}
          {!sinDatos && carga.en_curso && " Hay una actualización en curso."}
          {datos.puede_administrar && <> · <Link to="/gestion/cartera">Administrar cartera y datos</Link></>}
        </p>
      )}
      <Mensajes accion={accion} />

      {datos && (
        <>
          <div className="tarjetas-kpi">
            <div className="kpi">
              <span>Ventas a distribuidores</span><strong>Bs {compacto(i.ventas)}</strong>
              <small><Variacion valor={i.variacion_anual} /> vs. mismo período del año anterior</small>
            </div>
            <div className="kpi">
              <span>Margen de contribución</span><strong>Bs {compacto(i.margen)}</strong>
              <small>{i.margen_pct === null ? "Sin costo registrado" : `${porcentaje(i.margen_pct, 1)} de la venta sin IVA`} · <Variacion valor={i.variacion_margen} /></small>
            </div>
            <div className="kpi">
              <span>Distribuidores que compraron</span><strong>{i.con_compra} de {i.distribuidores}</strong>
              <small>{i.distribuidores - i.con_compra} sin compras en el período</small>
            </div>
            <div className="kpi">
              <span>Participación en las ventas</span>
              <strong>{i.participacion === null ? "—" : porcentaje(i.participacion, 1)}</strong>
              <small>{i.participacion === null ? "No aplica al filtrar por asesor o ciudad" : "de todas las ventas de la sucursal"}</small>
            </div>
          </div>
          {datos.periodo.mes_en_curso && <p className="nota">El período incluye {etiquetaMes(datos.periodo.mes_en_curso)}, que todavía no terminó.</p>}
          {i.cobertura_costo !== null && i.cobertura_costo < 0.98 && (
            <p className="alerta">
              El {porcentaje(1 - i.cobertura_costo, 1)} de las ventas del período no tiene costo en el kardex: esas ventas
              cuentan en Ventas pero no en Margen, así que el margen en Bs está subestimado.
            </p>
          )}
          {i.fuera_de_sucursal > 0 && (
            <p className="alerta">
              Bs {dinero(i.fuera_de_sucursal)} se vendieron en una sucursal distinta a la asignada al distribuidor.
              Abre la ficha de cada distribuidor para ver dónde compró.
            </p>
          )}

          <div className="panel">
            <h2>Situación de la cartera</h2>
            <div className="segmentos">
              {datos.segmentos.map((s) => (
                <button key={s.clave} type="button" className={`segmento seg-${s.clave} ${segmento === s.clave ? "elegido" : ""}`}
                  onClick={() => setSegmento(segmento === s.clave ? "" : s.clave)} title="Clic para ver solo estos distribuidores en la tabla">
                  <Insignia segmento={s.clave} />
                  <b>{s.distribuidores}</b>
                  <small>Bs {compacto(s.ventas_12m)} en los últimos 12 meses</small>
                </button>
              ))}
            </div>
            <p className="nota">
              Se calcula con meses completos (hasta {etiquetaMes(datos.periodo.ultimo_mes_completo)}) y no cambia con los filtros.
              En riesgo: sin compras en {datos.reglas.meses_sin_compra} meses o caída de {porcentaje(datos.reglas.caida_riesgo, 0)} o más
              frente a los 12 meses previos. Consolidado: compra en {datos.reglas.meses_consolidado} o más de los últimos 12 meses y supera
              la mediana (Bs {dinero(datos.reglas.mediana_12m)}). Por fortalecer: el resto de los que compran.
            </p>
          </div>

          <div className="panel">
            <h2>Evolución mensual</h2>
            <LineaMensual datos={datos.serie} series={SERIES} />
          </div>

          <div className="tres-columnas">
            <div className="panel">
              <h2>Por sucursal</h2>
              <BarrasH filas={grupo(datos.por_sucursal, NOMBRE_SUCURSAL)} elegido={NOMBRE_SUCURSAL[filtros.sucursal]}
                alElegir={(nombre) => { const clave = Object.keys(NOMBRE_SUCURSAL).find((k) => NOMBRE_SUCURSAL[k] === nombre); setFiltros((f) => ({ ...f, sucursal: f.sucursal === clave ? "" : clave, asesor: "" })); }} />
            </div>
            <div className="panel">
              <h2>Por asesor (cartera asignada)</h2>
              <BarrasH filas={grupo(datos.por_asesor)} elegido={filtros.asesor} alElegir={(nombre) => cambiarFiltro("asesor", nombre)} />
            </div>
            <div className="panel">
              <h2>Por ciudad del distribuidor</h2>
              <BarrasH filas={grupo(datos.por_ciudad)} elegido={filtros.ciudad} alElegir={(nombre) => cambiarFiltro("ciudad", nombre)} />
            </div>
          </div>
          <p className="nota">Clic en una barra para filtrar todo el tablero; otro clic quita el filtro.</p>

          <div className="panel">
            <h2>Líneas que más compran los distribuidores</h2>
            <BarrasH filas={datos.por_linea.map((l) => ({
              nombre: l.nombre, valor: l.ventas,
              detalle: `${porcentaje(l.participacion, 0)} · margen ${l.margen_pct === null ? "n.a." : porcentaje(l.margen_pct, 1)}`,
              titulo: `Ventas Bs ${dinero(l.ventas)} · Margen Bs ${dinero(l.margen)}`,
            }))} />
          </div>

          <div className="panel">
            <h2>Distribuidores ({tabla.length}{segmento ? ` · ${NOMBRES[segmento]}` : ""})</h2>
            <div className="formulario">
              <label className="ancho">Buscar
                <input value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Nombre, código, ciudad o asesor" />
              </label>
              {segmento && <button type="button" className="boton-secundario-accion" onClick={() => setSegmento("")}>Ver todos</button>}
            </div>
            <div className="tabla-scroll" style={{ maxHeight: 620 }}>
              <table className="tabla-productos">
                <thead>
                  <tr>
                    {COLUMNAS.map(([campo, titulo, numerica]) => (
                      <th key={campo} className={`ordenable ${numerica ? "num" : ""}`}
                        onClick={() => setOrden(([c, s]) => (c === campo ? [c, -s] : [campo, numerica ? -1 : 1]))}>
                        {titulo}{orden[0] === campo ? (orden[1] > 0 ? " ↑" : " ↓") : ""}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {tabla.map((d) => (
                    <tr key={d.codigo} className={`clic ${abierto === d.codigo ? "abierta" : ""}`}
                      onClick={() => setAbierto(abierto === d.codigo ? null : d.codigo)}>
                      <td>{d.nombre}<span className="sub">{d.ciudad} · {d.asesor}{d.fuera_de_sucursal > 0 ? " · compró en otra sucursal" : ""}</span></td>
                      <td><Insignia segmento={d.segmento} /><span className="sub">{d.motivo}</span></td>
                      <td className="num">{dinero(d.ventas)}</td>
                      <td className="num"><Variacion valor={d.variacion} /></td>
                      <td className="num">{dinero(d.margen)}</td>
                      <td className="num">{d.margen_pct === null ? "—" : porcentaje(d.margen_pct, 1)}</td>
                      <td className="num">{dinero(d.ventas_12m)}<span className="sub">{d.meses_con_compra} de 12 meses</span></td>
                      <td>{d.ultima_compra ? etiquetaMes(d.ultima_compra) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="nota">Clic en un distribuidor para ver su historia, qué líneas compra y quién le vendió.</p>
            {abierto && <Ficha codigo={abierto} desde={desde} hasta={hasta} cerrar={() => setAbierto(null)} />}
          </div>
        </>
      )}
    </Pagina>
  );
}
