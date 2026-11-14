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
