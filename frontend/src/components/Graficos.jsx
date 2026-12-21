// Gráficos del tablero, hechos a mano en SVG/HTML (sin librerías).
// Reglas que siguen: un solo eje, líneas de 2 px, cuadrícula discreta, leyenda
// siempre visible, el texto nunca lleva el color de la serie, y al pasar el
// mouse se ve el valor exacto.
import React, { useEffect, useRef, useState } from "react";
import { dinero } from "./Pagina.jsx";

export const COLORES = {
  ventas: "#2a78d6",
  margen: "#1baf7a",
  anterior: "#9aa3ad",
  cuadricula: "#e6e9ed",
  texto: "#52514e",
};
const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

export const etiquetaMes = (mes) => `${MESES[Number(mes.slice(5, 7)) - 1]} ${mes.slice(2, 4)}`;

// 12 500 -> "12,5 mil"; 1 250 000 -> "1,25 M". Para ejes y valores resumidos.
export function compacto(valor) {
  const n = Number(valor) || 0;
  const abs = Math.abs(n);
  const f = (x, d) => x.toLocaleString("es-BO", { maximumFractionDigits: d });
  if (abs >= 1e6) return `${f(n / 1e6, 2)} M`;
  if (abs >= 1e3) return `${f(n / 1e3, abs >= 1e5 ? 0 : 1)} mil`;
  return f(n, 0);
}

function useAncho() {
  const ref = useRef(null);
  const [ancho, setAncho] = useState(0);
  useEffect(() => {
    if (!ref.current) return undefined;
    const medir = () => setAncho(ref.current ? ref.current.clientWidth : 0);
    medir();
    const observador = new ResizeObserver(medir);
    observador.observe(ref.current);
    return () => observador.disconnect();
  }, []);
  return [ref, ancho];
}

// Índices consecutivos con dato: una línea no cruza los meses sin información.
function tramos(datos, clave) {
  const salida = [];
  let actual = [];
  datos.forEach((d, i) => {
    if (d[clave] === null || d[clave] === undefined) {
      if (actual.length) salida.push(actual);
      actual = [];
    } else actual.push(i);
  });
  if (actual.length) salida.push(actual);
  return salida;
}

// Tope "redondo" del eje: 1, 2, 2.5, 5 o 10 por una potencia de diez.
function topeRedondo(maximo) {
  if (maximo <= 0) return 1;
  const potencia = 10 ** Math.floor(Math.log10(maximo));
  return [1, 2, 2.5, 5, 10].map((m) => m * potencia).find((v) => v >= maximo);
}

/**
 * Evolución mensual. datos: [{ mes, ventas, margen, ventas_anterior, en_periodo, parcial }]
 * series: [{ clave, nombre, color, punteada }]
 */
export function LineaMensual({ datos, series, alto = 260 }) {
  const [ref, ancho] = useAncho();
  const [activo, setActivo] = useState(null);
  const m = { arriba: 12, derecha: 16, abajo: 28, izquierda: 62 };
  const w = Math.max(ancho - m.izquierda - m.derecha, 10);
  const h = alto - m.arriba - m.abajo;
  const valores = datos.flatMap((d) => series.map((s) => Number(d[s.clave]) || 0));
  const tope = topeRedondo(Math.max(...valores, 0));
  const piso = Math.min(...valores, 0) < 0 ? -topeRedondo(-Math.min(...valores)) : 0;
  const x = (i) => m.izquierda + (datos.length > 1 ? (i * w) / (datos.length - 1) : w / 2);
  const y = (v) => m.arriba + h - ((v - piso) / (tope - piso)) * h;
  const marcas = [0, 1, 2, 3, 4].map((i) => piso + ((tope - piso) * i) / 4);
  const cada = Math.max(1, Math.ceil(datos.length / Math.max(Math.floor(w / 64), 1)));
  const enPeriodo = datos.map((d, i) => (d.en_periodo ? i : -1)).filter((i) => i >= 0);
  const paso = datos.length > 1 ? w / (datos.length - 1) : w;
  // Banda del período elegido, recortada al área del gráfico.
  const bandaDesde = enPeriodo.length ? Math.max(m.izquierda, x(enPeriodo[0]) - paso / 2) : 0;
  const bandaHasta = enPeriodo.length ? Math.min(m.izquierda + w, x(enPeriodo[enPeriodo.length - 1]) + paso / 2) : 0;

  function mover(evento) {
    const caja = evento.currentTarget.getBoundingClientRect();
    const posicion = evento.clientX - caja.left - m.izquierda;
    setActivo(Math.min(datos.length - 1, Math.max(0, Math.round(posicion / paso))));
  }
  const punto = activo === null ? null : datos[activo];

  return (
    <div>
      <div className="leyenda">
        {series.map((s) => (
          <span key={s.clave}>
            <svg width="22" height="8" aria-hidden="true">
              <line x1="0" y1="4" x2="22" y2="4" stroke={s.color} strokeWidth="2" strokeDasharray={s.punteada ? "4 3" : ""} />
            </svg>
            {s.nombre}
          </span>
        ))}
        {enPeriodo.length > 0 && <span><i className="leyenda-banda" />Período elegido</span>}
      </div>
      <div ref={ref} className="grafico" style={{ height: alto }}>
        {ancho > 0 && datos.length > 0 && (
          <svg width={ancho} height={alto} onMouseMove={mover} onMouseLeave={() => setActivo(null)} role="img"
            aria-label="Evolución mensual de ventas y margen">
            {enPeriodo.length > 0 && (
              <rect x={bandaDesde} y={m.arriba} height={h} fill="#eef3fa" width={Math.max(bandaHasta - bandaDesde, 4)} />
            )}
            {marcas.map((v) => (
              <g key={v}>
                <line x1={m.izquierda} x2={m.izquierda + w} y1={y(v)} y2={y(v)} stroke={COLORES.cuadricula}
                  strokeWidth={v === 0 ? 1.5 : 1} />
                <text x={m.izquierda - 8} y={y(v) + 4} textAnchor="end" fontSize="11" fill={COLORES.texto}>{compacto(v)}</text>
              </g>
            ))}
            {datos.map((d, i) => (i % cada === 0 || i === datos.length - 1) && (i === datos.length - 1 || datos.length - 1 - i >= cada * 0.6) && (
              <text key={d.mes} x={x(i)} y={alto - 8} textAnchor={i === datos.length - 1 ? "end" : "middle"} fontSize="11" fill={COLORES.texto}>{etiquetaMes(d.mes)}</text>
            ))}
            {series.flatMap((s) => tramos(datos, s.clave).map((tramo, n) => (
              <polyline key={`${s.clave}-${n}`} fill="none" stroke={s.color} strokeWidth="2" strokeLinejoin="round"
                strokeDasharray={s.punteada ? "4 3" : ""}
                points={tramo.map((i) => `${x(i)},${y(Number(datos[i][s.clave]))}`).join(" ")} />
            )))}
            {datos.map((d, i) => d.parcial && series.filter((s) => !s.punteada).map((s) => (
              <circle key={s.clave} cx={x(i)} cy={y(Number(d[s.clave]) || 0)} r="4" fill="white" stroke={s.color} strokeWidth="2" />
            )))}
            {punto && (
              <g pointerEvents="none">
                <line x1={x(activo)} x2={x(activo)} y1={m.arriba} y2={m.arriba + h} stroke="#8a929b" strokeWidth="1" />
                {series.filter((s) => punto[s.clave] !== null && punto[s.clave] !== undefined).map((s) => (
                  <circle key={s.clave} cx={x(activo)} cy={y(Number(punto[s.clave]))} r="4.5" fill={s.color} stroke="white" strokeWidth="2" />
                ))}
              </g>
            )}
          </svg>
        )}
        {punto && (
          <div className="globo" style={x(activo) > ancho / 2 ? { right: ancho - x(activo) + 12 } : { left: x(activo) + 12 }}>
            <strong>{etiquetaMes(punto.mes)}{punto.parcial ? " · mes en curso" : ""}</strong>
            {series.map((s) => (
              <div key={s.clave}><i style={{ background: s.color }} />{s.nombre}:{" "}
                <b>{punto[s.clave] === null || punto[s.clave] === undefined ? "sin datos" : `Bs ${dinero(punto[s.clave])}`}</b></div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

/**
 * Barras horizontales con el valor escrito. filas: [{ nombre, valor, detalle, titulo }]
 * Sirve para comparar categorías (sucursal, asesor, ciudad, línea).
 */
export function BarrasH({ filas, color = COLORES.ventas, vacio = "Sin ventas en el período.", alElegir, elegido }) {
  const maximo = Math.max(...filas.map((f) => Number(f.valor) || 0), 0);
  if (filas.length === 0 || maximo <= 0) return <p className="nota">{vacio}</p>;
  return (
    <div className="barras">
      {filas.map((f) => {
        const contenido = (
          <>
            <span className="barra-nombre" title={f.nombre}>{f.nombre}</span>
            <span className="barra-pista">
              <span className="barra-relleno" style={{ width: `${Math.max(((Number(f.valor) || 0) / maximo) * 100, 0)}%`, background: color }} />
            </span>
            <span className="barra-valor">{compacto(f.valor)}</span>
            <span className="barra-detalle">{f.detalle}</span>
          </>
        );
        return alElegir ? (
          <button type="button" key={f.nombre} className={`barra ${elegido === f.nombre ? "elegida" : ""}`} title={f.titulo}
            onClick={() => alElegir(f.nombre)}>{contenido}</button>
        ) : (
          <div key={f.nombre} className="barra" title={f.titulo}>{contenido}</div>
        );
      })}
    </div>
  );
}

// Variación con flecha: el signo no depende solo del color.
export function Variacion({ valor, sufijo = "" }) {
  if (valor === null || valor === undefined) return <span className="variacion neutra">sin base{sufijo}</span>;
  const sube = valor >= 0;
  return (
    <span className={`variacion ${sube ? "sube" : "baja"}`}>
      {sube ? "▲" : "▼"} {Math.abs(valor * 100).toFixed(Math.abs(valor) >= 1 ? 0 : 1)} %{sufijo}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Mapa de capital (treemap). Reparte el área según el valor de cada ítem, así
// que el tamaño se compara de un vistazo sin leer un solo número.
// filas: [{ id, nombre, valor, detalle, titulo, tono }]  tono: 0 = bien, 1 = mal.
// ---------------------------------------------------------------------------

// Reparte una fila de rectángulos dentro del espacio libre (algoritmo
// "squarified": prioriza rectángulos cuadrados, que son los más fáciles de
// comparar; con tiras muy alargadas el ojo se equivoca).
function acomodar(valores, x, y, ancho, alto) {
  const salida = [];
  let restantes = valores.slice();
  let libre = { x, y, ancho, alto };
  const peor = (fila, lado, escala) => {
    const suma = fila.reduce((t, v) => t + v, 0) * escala;
    const max = Math.max(...fila) * escala;
    const min = Math.min(...fila) * escala;
    if (suma <= 0 || lado <= 0) return Infinity;
    return Math.max((lado * lado * max) / (suma * suma), (suma * suma) / (lado * lado * min));
  };
  while (restantes.length) {
    const total = restantes.reduce((t, v) => t + v.valor, 0);
    const area = libre.ancho * libre.alto;
    const escala = total > 0 ? area / total : 0;
    const corto = Math.min(libre.ancho, libre.alto);
    const fila = [restantes[0]];
    let resto = restantes.slice(1);
    while (resto.length) {
      const prueba = fila.concat([resto[0]]);
      if (peor(prueba.map((f) => f.valor), corto, escala) > peor(fila.map((f) => f.valor), corto, escala)) break;
      fila.push(resto[0]);
      resto = resto.slice(1);
    }
    const sumaFila = fila.reduce((t, f) => t + f.valor, 0) * escala;
    const horizontal = libre.ancho >= libre.alto;
    const grosor = corto > 0 ? sumaFila / corto : 0;
    let avance = 0;
    fila.forEach((f) => {
      const largo = sumaFila > 0 ? (f.valor * escala * corto) / sumaFila : 0;
      salida.push(horizontal
        ? { ...f, x: libre.x, y: libre.y + avance, ancho: grosor, alto: largo }
        : { ...f, x: libre.x + avance, y: libre.y, ancho: largo, alto: grosor });
      avance += largo;
    });
    libre = horizontal
      ? { x: libre.x + grosor, y: libre.y, ancho: libre.ancho - grosor, alto: libre.alto }
      : { x: libre.x, y: libre.y + grosor, ancho: libre.ancho, alto: libre.alto - grosor };
    restantes = resto;
    if (libre.ancho < 0.5 || libre.alto < 0.5) break;
  }
  return salida;
}

// Bandas en vez de degradado: un degradado que va del azul al ámbar pasa por
// tonos sucios en el medio y obliga a interpretar matices. Cuatro bandas se
// leen de un vistazo y se explican en una línea de leyenda.
export const BANDAS_ROTACION = [
  { hasta: 180, nombre: "Hasta 6 meses", color: "#cfe2f7", texto: "#2d2c2a" },
  { hasta: 365, nombre: "6 meses a 1 año", color: "#6ca7e4", texto: "#17304d" },
  { hasta: 730, nombre: "1 a 2 años", color: "#d79a4a", texto: "#3b2608" },
  { hasta: null, nombre: "Más de 2 años o sin ventas", color: "#9c5a12", texto: "#ffffff" },
];

export function bandaDeRotacion(dias) {
  if (dias === null || dias === undefined) return BANDAS_ROTACION[BANDAS_ROTACION.length - 1];
  return BANDAS_ROTACION.find((b) => b.hasta !== null && dias <= b.hasta)
      || BANDAS_ROTACION[BANDAS_ROTACION.length - 1];
}

export function LeyendaBandas() {
  return (
    <ul className="leyenda-bandas">
      {BANDAS_ROTACION.map((b) => (
        <li key={b.nombre}><i style={{ background: b.color }} aria-hidden="true" />{b.nombre}</li>
      ))}
    </ul>
  );
}

export function Treemap({ filas, alto = 320, alElegir, elegido, vacio = "Sin datos." }) {
  const [ref, ancho] = useAncho();
  const [activo, setActivo] = useState(null);
  const utiles = (filas || []).filter((f) => Number(f.valor) > 0);
  if (!utiles.length) return <p className="nota">{vacio}</p>;
  const ordenadas = utiles.slice().sort((a, b) => b.valor - a.valor);
  const cajas = ancho > 0 ? acomodar(ordenadas, 0, 0, ancho, alto) : [];
  const total = ordenadas.reduce((t, f) => t + f.valor, 0);
  const sobre = activo !== null ? cajas.find((c) => c.id === activo) : null;
  return (
    <div className="grafico" ref={ref}>
      {ancho > 0 && (
        <svg width={ancho} height={alto} role="img" aria-label="Capital inmovilizado por línea">
          {cajas.map((c) => {
            const estrecha = c.ancho < 54 || c.alto < 26;
            return (
              <g key={c.id}
                 onMouseEnter={() => setActivo(c.id)} onMouseLeave={() => setActivo(null)}
                 onClick={alElegir ? () => alElegir(c.id === elegido ? null : c.id) : undefined}
                 style={{ cursor: alElegir ? "pointer" : "default" }}>
                <title>{c.titulo || `${c.nombre}: Bs ${dinero(c.valor)}`}</title>
                <rect x={c.x} y={c.y} width={Math.max(c.ancho - 2, 0)} height={Math.max(c.alto - 2, 0)}
                      rx="3" fill={c.color || BANDAS_ROTACION[0].color}
                      stroke={c.id === elegido ? "#2d2c2a" : "#ffffff"}
                      strokeWidth={c.id === elegido ? 2.5 : 1} />
                {!estrecha && (
                  <>
                    <text x={c.x + 8} y={c.y + 19} fontSize="12" fontWeight="600"
                          fill={c.textoColor || "#2d2c2a"}>
                      {c.nombre.length > Math.floor(c.ancho / 7.4) ? `${c.nombre.slice(0, Math.max(Math.floor(c.ancho / 7.4) - 1, 2))}…` : c.nombre}
                    </text>
                    {c.alto > 42 && (
                      <text x={c.x + 8} y={c.y + 35} fontSize="11" opacity="0.85"
                            fill={c.textoColor || COLORES.texto}>
                        {compacto(c.valor)}
                      </text>
                    )}
                  </>
                )}
              </g>
            );
          })}
        </svg>
      )}
      {sobre && (
        <p className="nota" aria-live="polite">
          <strong>{sobre.nombre}</strong> · Bs {dinero(sobre.valor)} ({porcentajeSimple(sobre.valor, total)} del total)
          {sobre.detalle ? ` · ${sobre.detalle}` : ""}
        </p>
      )}
    </div>
  );
}

const porcentajeSimple = (valor, total) =>
  total > 0 ? `${((valor / total) * 100).toLocaleString("es-BO", { maximumFractionDigits: 1 })} %` : "n.a.";

// ---------------------------------------------------------------------------
// Dispersión con una línea de corte. Para cruzar dos magnitudes y ver de
// inmediato quién queda del lado problemático.
// puntos: [{ id, nombre, x, y, tamano, detalle, titulo, alerta }]
// ---------------------------------------------------------------------------
export function Dispersion({ puntos, etiquetaX, etiquetaY, corteX, alto = 340, alElegir, elegido,
                             logX = false, vacio = "Sin datos." }) {
  const [ref, ancho] = useAncho();
  const [activo, setActivo] = useState(null);
  const utiles = (puntos || []).filter((p) => p.x !== null && p.x !== undefined && p.y > 0);
  if (!utiles.length) return <p className="nota">{vacio}</p>;
  const margen = { arriba: 26, derecha: 20, abajo: 46, izquierda: 62 };
  const anchoUtil = Math.max(ancho - margen.izquierda - margen.derecha, 10);
  const altoUtil = alto - margen.arriba - margen.abajo;
  const ejeX = (v) => (logX ? Math.log10(Math.max(v, 1)) : v);
  const maxX = Math.max(...utiles.map((p) => ejeX(p.x))) * 1.05 || 1;
  const minX = logX ? Math.min(...utiles.map((p) => ejeX(p.x))) * 0.95 : 0;
  const maxY = topeRedondo(Math.max(...utiles.map((p) => p.y)));
  const maxTam = Math.max(...utiles.map((p) => p.tamano || 0), 1);
  const px = (v) => margen.izquierda + ((ejeX(v) - minX) / (maxX - minX)) * anchoUtil;
  const py = (v) => margen.arriba + altoUtil - (v / maxY) * altoUtil;
  const radio = (t) => 5 + Math.sqrt((t || 0) / maxTam) * 16;
  const sobre = activo !== null ? utiles.find((p) => p.id === activo) : null;
  const marcasY = [0, 0.25, 0.5, 0.75, 1].map((f) => maxY * f);
  // Marcas del eje X en valores que significan algo para quien lee: meses y
  // años, no potencias de diez.
  const candidatasX = logX ? [30, 90, 180, 365, 730, 1825, 3650, 7300, 18250]
                           : [0, 0.25, 0.5, 0.75, 1].map((f) => maxX * f);
  const nombreX = (v) => {
    if (!logX) return compacto(v);
    if (v >= 365) return `${Math.round(v / 365)} a`;
    return `${Math.round(v / 30)} m`;
  };
  return (
    <div className="grafico" ref={ref}>
      {ancho > 0 && (
        <svg width={ancho} height={alto} role="img" aria-label={`${etiquetaY} contra ${etiquetaX}`}>
          {marcasY.map((v) => (
            <g key={v}>
              <line x1={margen.izquierda} x2={ancho - margen.derecha} y1={py(v)} y2={py(v)}
                    stroke={COLORES.cuadricula} strokeWidth="1" />
              <text x={margen.izquierda - 8} y={py(v) + 4} fontSize="11" textAnchor="end" fill={COLORES.texto}>
                {compacto(v)}
              </text>
            </g>
          ))}
          {candidatasX
            .filter((v) => ejeX(v) >= minX && ejeX(v) <= maxX)
            .map((v) => (
              <g key={`x${v}`}>
                <line x1={px(v)} x2={px(v)} y1={alto - margen.abajo} y2={alto - margen.abajo + 4}
                      stroke={COLORES.cuadricula} strokeWidth="1" />
                <text x={px(v)} y={alto - margen.abajo + 17} fontSize="11" textAnchor="middle"
                      fill={COLORES.texto}>{nombreX(v)}</text>
              </g>
            ))}
          {corteX !== undefined && corteX > minX && (
            <g>
              <line x1={px(corteX)} x2={px(corteX)} y1={margen.arriba} y2={alto - margen.abajo}
                    stroke="#b06a18" strokeWidth="1" strokeDasharray="5 4" />
              <text x={px(corteX) + 6} y={margen.arriba - 8} fontSize="11" fill="#b06a18">
                1 año de stock
              </text>
            </g>
          )}
          {utiles.map((p) => (
            <g key={p.id}
               onMouseEnter={() => setActivo(p.id)} onMouseLeave={() => setActivo(null)}
               onClick={alElegir ? () => alElegir(p.id === elegido ? null : p.id) : undefined}
               style={{ cursor: alElegir ? "pointer" : "default" }}>
              <title>{p.titulo || p.nombre}</title>
              <circle cx={px(p.x)} cy={py(p.y)} r={radio(p.tamano)}
                      fill={p.alerta ? "rgba(176,106,24,.45)" : "rgba(42,120,214,.38)"}
                      stroke={p.id === elegido ? "#52514e" : (p.alerta ? "#b06a18" : COLORES.ventas)}
                      strokeWidth={p.id === elegido ? 2.5 : 1.5} />
            </g>
          ))}
          <line x1={margen.izquierda} x2={ancho - margen.derecha} y1={alto - margen.abajo}
                y2={alto - margen.abajo} stroke={COLORES.cuadricula} strokeWidth="1" />
          <text x={ancho - margen.derecha} y={alto - 6} fontSize="11" textAnchor="end" fill={COLORES.texto}>
            {etiquetaX}
          </text>
          <text x={margen.izquierda - 54} y={14} fontSize="11" fill={COLORES.texto}>{etiquetaY}</text>
        </svg>
      )}
      <p className="nota" aria-live="polite">
        {sobre
          ? <><strong>{sobre.nombre}</strong>{sobre.detalle ? ` · ${sobre.detalle}` : ""}</>
          : "Cada burbuja es una línea; el tamaño es lo que vendió. Pasa el mouse o haz clic para ver el detalle."}
      </p>
    </div>
  );
}
