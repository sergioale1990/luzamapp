import React, { useEffect, useMemo, useState } from "react";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, cantidad, dinero, porcentaje, useAccion } from "../../components/Pagina.jsx";
import { BarrasH, COLORES, Dispersion, LeyendaBandas, Treemap, bandaDeRotacion } from "../../components/Graficos.jsx";

const MESES = [
  { valor: 6, texto: "6 meses" },
  { valor: 12, texto: "12 meses" },
  { valor: 24, texto: "24 meses" },
];
// Por encima de cinco años el número exacto de días no dice nada nuevo.
const TOPE_DIAS = 1825;
// En las tablas el código de almacén no dice nada; el nombre corto sí.
const NOMBRE_CORTO = {
  "05494": "Depósito", "05405": "Sucre", "05406": "La Paz",
  "05498": "Taller", "05495": "Showroom",
};
const almacenes = (codigos) => codigos.map((c) => NOMBRE_CORTO[c] || c).join(", ");
// Cómo se nombra un producto en todas las tablas: primero el código de fábrica,
// que es el modelo del equipo y es lo que se reconoce a simple vista; después el
// código interno, que sirve para buscarlo en el ERP.
const nombreProducto = (p) =>
  `${p.codigo_fabrica ? `${p.codigo_fabrica} · ` : ""}${p.producto} — ${p.descripcion}`;
// Mover media bomba no es una instrucción: para una lista de acciones se
// redondea hacia arriba.
const enteras = (valor) => cantidad(Math.ceil(Number(valor)));

const dias = (valor) =>
  valor === null || valor === undefined ? "Sin ventas" : valor > TOPE_DIAS ? "Más de 5 años" : cantidad(Math.round(valor));

function Indicador({ titulo, valor, detalle, alerta }) {
  return (
    <div className={`indicador${alerta ? " indicador-alerta" : ""}`}>
      <span className="indicador-titulo">{titulo}</span>
      <strong>{valor}</strong>
      {detalle && <span className="indicador-detalle">{detalle}</span>}
    </div>
  );
}

function Tabla({ encabezados, filas, vacio = "Sin datos.", numericas = [] }) {
  if (!filas.length) return <p className="nota">{vacio}</p>;
  return (
    <table className="tabla-productos">
      <thead>
        <tr>{encabezados.map((h, i) => <th key={h} className={numericas.includes(i) ? "num" : undefined}>{h}</th>)}</tr>
      </thead>
      <tbody>
        {filas.map((fila, i) => (
          <tr key={fila.clave || i} title={fila.titulo}>
            {fila.celdas.map((c, j) => (
              <td key={j} className={numericas.includes(j) ? "num" : undefined}>{c}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function TableroInventario() {
  const [meses, setMeses] = useState(12);
  const [factor, setFactor] = useState("1");
  // Vacío = el del ERP. Se puede fijar otro para comparar con el criterio del
  // comparativo de gestiones, que usa el paralelo de la fecha.
  const [tipoCambio, setTipoCambio] = useState("");
  const [tcEnUso, setTcEnUso] = useState("");
  const [datos, setDatos] = useState(null);
  const [linea, setLinea] = useState(null);
  const [consignacion, setConsignacion] = useState(null);
  const [exactitud, setExactitud] = useState(null);
  const accion = useAccion();

  useEffect(() => {
    accion.ejecutar(async () => {
      setDatos(await analitica.obtener("/inventario", { meses, factor, lentos: 10, tipo_cambio: tcEnUso }));
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [meses, factor, tcEnUso]);

  useEffect(() => {
    accion.ejecutar(async () => {
      const [c, e] = await Promise.all([
        analitica.obtener("/inventario/consignacion", {}),
        analitica.obtener("/inventario/exactitud", { meses: 24 }),
      ]);
      setConsignacion(c);
      setExactitud(e);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const dormido = useMemo(() => {
    if (!datos) return null;
    const tramos = datos.antiguedad.filter((a) => a.nombre === "Más de un año" || a.nombre === "Nunca se vendió");
    return {
      costo: tramos.reduce((t, a) => t + a.costo, 0),
      productos: tramos.reduce((t, a) => t + a.productos, 0),
    };
  }, [datos]);

  const cajas = useMemo(() => {
    if (!datos) return [];
    return datos.lineas.slice(0, 40).map((l) => {
      const banda = bandaDeRotacion(l.dias_inventario);
      return {
        id: l.id,
        nombre: l.nombre,
        valor: l.costo,
        color: banda.color,
        textoColor: banda.texto,
        detalle: `${dias(l.dias_inventario)} de inventario · ${l.origen}`,
        titulo: `${l.nombre}: Bs ${dinero(l.costo)} inmovilizados · ${dias(l.dias_inventario)} de inventario · vendió Bs ${dinero(l.costo_vendido)} al costo`,
      };
    });
  }, [datos]);

  const burbujas = useMemo(() => {
    if (!datos) return [];
    return datos.lineas
      .filter((l) => l.costo > 0)
      .map((l) => ({
        id: l.id,
        nombre: l.nombre,
        x: Math.min(l.dias_inventario ?? TOPE_DIAS * 2, TOPE_DIAS * 2),
        y: l.costo,
        tamano: l.costo_vendido,
        alerta: (l.dias_inventario ?? Infinity) > 365,
        detalle: `Bs ${dinero(l.costo)} inmovilizados · ${dias(l.dias_inventario)} de inventario · vendió Bs ${dinero(l.costo_vendido)} · ${l.origen}`,
        titulo: `${l.nombre}: ${dias(l.dias_inventario)} de inventario`,
      }));
  }, [datos]);

  const lentosDeLinea = useMemo(() => {
    if (!datos) return [];
    const grupos = linea ? datos.lentos.filter((g) => g.linea === linea) : datos.lentos;
    return grupos.flatMap((g) =>
      g.productos.map((p) => ({
        clave: `${g.linea}-${p.producto}`,
        titulo: p.descripcion,
        celdas: [
          g.linea_nombre,
          nombreProducto(p),
          cantidad(p.unidades),
          dinero(p.costo),
          cantidad(p.unidades_vendidas),
          p.dias_sin_vender === null ? "Nunca se vendió" : cantidad(p.dias_sin_vender),
          almacenes(p.almacenes),
        ],
      }))
    );
  }, [datos, linea]);

  const nombreLinea = linea && datos ? (datos.lineas.find((l) => l.id === linea) || {}).nombre : null;

  return (
    <Pagina
      titulo="Tablero de inventario"
      descripcion="Dónde está el capital, qué no rota, qué falta reponer y qué conviene trasladar. Todo al costo y en bolivianos."
    >
      <Mensajes accion={accion} />

      <div className="panel">
        <div className="filtros">
          <label>
            Período de ventas
            <select value={meses} onChange={(e) => setMeses(Number(e.target.value))}>
              {MESES.map((m) => <option key={m.valor} value={m.valor}>{m.texto}</option>)}
            </select>
          </label>
          <label>
            Factor de cobertura
            <input type="range" min="0.5" max="2" step="0.25" value={factor}
                   onChange={(e) => setFactor(e.target.value)} />
            <span className="nota">
              ×{factor} sobre el intervalo real de reposición de cada línea
            </span>
          </label>
          <label>
            Tipo de cambio
            <span>
              <input type="number" step="0.01" min="0" style={{ width: 90 }}
                     value={tipoCambio} placeholder={datos?.parametros?.tipo_cambio ?? ""}
                     onChange={(e) => setTipoCambio(e.target.value)}
                     onBlur={() => setTcEnUso(tipoCambio)}
                     onKeyDown={(e) => { if (e.key === "Enter") setTcEnUso(tipoCambio); }} />
              {tcEnUso && (
                <button type="button" className="enlace" style={{ marginLeft: 8 }}
                        onClick={() => { setTipoCambio(""); setTcEnUso(""); }}>
                  usar el del ERP
                </button>
              )}
            </span>
            <span className="nota">Bs por USD, para el costo de reposición</span>
          </label>
          <button type="button" className="secundario"
                  onClick={() => accion.ejecutar(async () =>
                    analitica.descargar("/inventario",
                                        { meses, factor, lentos: 10, tipo_cambio: tcEnUso, formato: "xlsx" },
                                        "inventario.xlsx"))}>
            Descargar Excel
          </button>
        </div>
      </div>

      {datos && (
        <>
          <div className="indicadores">
            <Indicador titulo="Inventario al costo" valor={`Bs ${dinero(datos.total.costo)}`}
                       detalle={`${cantidad(datos.total.productos)} productos en ${cantidad(datos.total.lineas)} líneas`} />
            <Indicador titulo="En almacenes que venden" valor={`Bs ${dinero(datos.total.costo_en_venta)}`}
                       detalle={porcentaje(datos.total.costo_en_venta / datos.total.costo, 1) + " del total"} />
            <Indicador titulo="En exhibición" valor={`Bs ${dinero(datos.total.costo_en_exhibicion)}`}
                       detalle="Showroom: hay que traspasar para vender" />
            {dormido && (
              <Indicador titulo="Sin venderse hace más de un año" valor={`Bs ${dinero(dormido.costo)}`}
                         detalle={`${cantidad(dormido.productos)} productos · ${porcentaje(dormido.costo / datos.total.costo, 1)} del inventario`}
                         alerta />
            )}
          </div>

          {!datos.valorizacion && datos.parametros.aviso_tipo_cambio && (
            <p className="alerta">
              No se pudo calcular el costo de reposición porque no se pudo leer el tipo de cambio del
              ERP: {datos.parametros.aviso_tipo_cambio} Falta ejecutar{" "}
              <code>db/erp/permisos_inventario.sql</code>, o puedes escribir el tipo de cambio arriba
              para calcularlo igual. El resto del tablero no se ve afectado.
            </p>
          )}

          {datos.valorizacion && (
            <div className="panel">
              <h2>Costo histórico contra costo de reposición</h2>
              <p className="nota">
                El costo en bolivianos de cada producto quedó fijado al tipo de cambio del día en que
                entró. Multiplicar su costo en dólares por el tipo de cambio de hoy
                ({datos.valorizacion.tipo_cambio} Bs/USD, {datos.parametros.tipo_cambio_fecha}) dice
                lo que costaría reponerlo. La diferencia es <strong>resultado por tenencia</strong>:
                ganancia real, pero por una sola vez, que se agota al reponer el stock. No es margen
                comercial y no sirve para fijar precios.
              </p>
              <div className="indicadores">
                <Indicador titulo="Inventario al costo histórico"
                           valor={`Bs ${dinero(datos.valorizacion.costo_historico)}`}
                           detalle={`USD ${dinero(datos.valorizacion.costo_usd)} · tipo de cambio implícito ${datos.valorizacion.tipo_implicito.toFixed(2)}`} />
                <Indicador titulo="Costo de reponerlo hoy"
                           valor={`Bs ${dinero(datos.valorizacion.costo_reposicion)}`}
                           detalle={`a ${datos.valorizacion.tipo_cambio} Bs/USD`} />
                <Indicador titulo="Diferencia no contabilizada"
                           valor={`Bs ${dinero(datos.valorizacion.brecha)}`}
                           detalle={`${porcentaje(datos.valorizacion.brecha_relativa, 1)} sobre el costo del libro`}
                           alerta />
                <Indicador titulo="Resultado por tenencia del período"
                           valor={`Bs ${dinero(datos.valorizacion.tenencia_realizada)}`}
                           detalle="Parte del margen que no es margen comercial"
                           alerta />
              </div>
              {datos.valorizacion.sin_costo_usd > 0 && (
                <p className="alerta">
                  Bs {dinero(datos.valorizacion.sin_costo_usd)} de inventario no tienen costo en
                  dólares en el ERP y quedaron fuera del costo de reposición.
                </p>
              )}
              <p className="nota">
                En el período se vendió mercadería que costó Bs{" "}
                {dinero(datos.valorizacion.vendido_historico)} según el libro (tipo de cambio
                implícito {datos.valorizacion.tipo_implicito_vendido.toFixed(2)}) y que hoy costaría
                Bs {dinero(datos.valorizacion.vendido_reposicion)} reponer.
              </p>
              <Tabla
                encabezados={["Línea", "Costo histórico Bs", "Costo de reposición Bs", "Diferencia Bs",
                              "Tipo de cambio implícito"]}
                numericas={[1, 2, 3, 4]}
                filas={datos.lineas
                  .filter((l) => l.brecha !== null && l.brecha > 0)
                  .sort((a, b) => b.brecha - a.brecha)
                  .slice(0, 12)
                  .map((l) => ({
                    clave: l.id,
                    titulo: `${l.nombre}: USD ${dinero(l.costo_usd)}`,
                    celdas: [l.nombre, dinero(l.costo), dinero(l.costo_reposicion), dinero(l.brecha),
                             l.tipo_implicito === null ? "n.a." : l.tipo_implicito.toFixed(2)],
                  }))}
                vacio="Sin diferencias que informar." />
              <p className="nota">
                Un tipo de cambio implícito de 6,96 significa que esa mercadería entró antes de la
                devaluación y sigue valorizada a ese precio.
              </p>
            </div>
          )}

          <div className="panel">
            <h2>Dónde está el capital</h2>
            <p className="nota">
              Cada rectángulo es una línea y su tamaño es el capital inmovilizado; el color dice
              cuánto tarda en venderse ese stock. Haz clic en una línea para filtrar las tablas de abajo.
            </p>
            <LeyendaBandas />
            <Treemap filas={cajas} alElegir={setLinea} elegido={linea} />
          </div>

          <div className="panel">
            <h2>Rotación por línea</h2>
            <p className="nota">
              Días de inventario contra capital inmovilizado; el tamaño de la burbuja es lo que vendió
              la línea. Todo lo que está a la derecha de la línea punteada tiene más de un año de stock.
              Escala logarítmica, porque hay líneas con décadas de existencias.
            </p>
            <Dispersion puntos={burbujas} etiquetaX="Días de inventario" etiquetaY="Capital Bs"
                        corteX={365} logX alElegir={setLinea} elegido={linea} />
          </div>

          <div className="dos-columnas">
            <div className="panel">
              <h2>Antigüedad del stock</h2>
              <BarrasH
                filas={datos.antiguedad.map((a) => ({
                  nombre: a.nombre, valor: a.costo,
                  detalle: `${cantidad(a.productos)} productos`,
                  titulo: `Bs ${dinero(a.costo)} en ${cantidad(a.productos)} productos`,
                }))}
                color={COLORES.ventas} vacio="Sin existencias." />
            </div>
            <div className="panel">
              <h2>Por almacén</h2>
              <Tabla
                encabezados={["Almacén", "Inventario Bs", "Vendido en el período Bs", "Productos"]}
                numericas={[1, 2, 3]}
                filas={datos.almacenes.map((a) => ({
                  clave: a.codigo,
                  titulo: a.vende ? "Almacén de venta" : "Exhibición: desde aquí no se vende",
                  celdas: [a.nombre, dinero(a.costo), dinero(a.costo_vendido), cantidad(a.productos)],
                }))} />
            </div>
          </div>

          <div className="panel">
            <h2>
              Menor movimiento {nombreLinea ? `· ${nombreLinea}` : "· todas las líneas"}
            </h2>
            <p className="nota">
              Los diez productos de cada línea que menos se movieron en el período.
              {linea && <> <button type="button" className="enlace" onClick={() => setLinea(null)}>Ver todas las líneas</button></>}
            </p>
            <Tabla
              encabezados={["Línea", "Producto", "Unidades", "Valor Bs", "Vendidas", "Días sin vender", "Almacenes"]}
              numericas={[2, 3, 4, 5]}
              filas={lentosDeLinea.slice(0, linea ? 50 : 60)}
              vacio="Sin productos con existencia en esta línea." />
          </div>

          <div>
            <div className="panel panel-ancho">
              <h2>Qué reponer</h2>
              <p className="nota">
                Demanda diaria del período por la cobertura que exige cada línea, contra lo disponible.
                {datos.quiebres_total > 0 && ` Incluye ${cantidad(datos.quiebres_total)} productos que se vendieron y hoy están en cero.`}
              </p>
              <Tabla
                encabezados={["Producto", "Línea", "Disponible", "Faltan", "Días de stock", "Costo Bs"]}
                numericas={[2, 3, 4, 5]}
                filas={datos.reposicion
                  .filter((r) => !linea || r.linea === linea)
                  .slice(0, 25)
                  .map((r) => ({
                    clave: r.producto,
                    titulo: `${r.descripcion} · cobertura ${cantidad(Math.round(r.cobertura_dias))} días${r.cobertura_medida ? " (medida)" : " (supuesta por origen)"}`,
                    celdas: [
                      nombreProducto(r), r.linea_nombre,
                      cantidad(r.disponible), enteras(r.faltan),
                      r.quiebre ? "En cero" : cantidad(Math.round(r.dias_de_stock)),
                      dinero(r.costo_reposicion),
                    ],
                  }))}
                vacio="Nada por reponer con el criterio actual." />
            </div>
            <div className="panel panel-ancho">
              <h2>Qué trasladar</h2>
              <p className="nota">
                Excedente sobre la propia cobertura de un almacén frente al faltante de otro. Todo el
                stock del showroom cuenta como excedente: desde ahí hay que traspasar para vender.
              </p>
              <Tabla
                encabezados={["Producto", "Unidades", "Valor Bs", "Desde", "Hacia"]}
                numericas={[1, 2]}
                filas={datos.traslados
                  .filter((s) => !linea || s.linea === linea)
                  .slice(0, 25)
                  .map((s) => ({
                    clave: s.producto,
                    titulo: s.descripcion,
                    celdas: [
                      nombreProducto(s), enteras(s.unidades), dinero(s.costo),
                      almacenes(s.desde), almacenes(s.hacia),
                    ],
                  }))}
                vacio="Sin traslados sugeridos con el criterio actual." />
            </div>
          </div>

          {consignacion && (
            <div className="panel">
              <h2>Consignación · {consignacion.nombre}</h2>
              <p className="nota">
                Mercadería nuestra en poder del distribuidor: lo que nos costó contra lo que debería
                facturarse a la lista {consignacion.lista}. Tipo de cambio {consignacion.tipo_cambio} Bs por USD.
              </p>
              <div className="indicadores">
                <Indicador titulo="Al costo" valor={`Bs ${dinero(consignacion.total_costo)}`}
                           detalle={`${cantidad(consignacion.productos.length)} productos`} />
                <Indicador titulo={`A precio de lista ${consignacion.lista}`}
                           valor={`Bs ${dinero(consignacion.total_precio)}`} />
                <Indicador titulo="Diferencia" valor={`Bs ${dinero(consignacion.margen)}`}
                           detalle="Margen que está en su poder" />
              </div>
              <Tabla
                encabezados={["Producto", "Línea", "Unidades", "Costo Bs", "Precio lista Bs", "Diferencia Bs"]}
                numericas={[2, 3, 4, 5]}
                filas={consignacion.productos.slice(0, 15).map((p) => ({
                  clave: p.producto, titulo: p.descripcion,
                  celdas: [
                    nombreProducto(p), p.linea_nombre, cantidad(p.unidades),
                    dinero(p.costo), p.precio === null ? "Sin precio" : dinero(p.precio),
                    p.margen === null ? "n.a." : dinero(p.margen),
                  ],
                }))} />
              <p className="nota">
                <button type="button" className="enlace"
                        onClick={() => accion.ejecutar(async () =>
                          analitica.descargar("/inventario/consignacion", { formato: "xlsx" }, "consignacion.xlsx"))}>
                  Descargar el detalle completo en Excel
                </button>
              </p>
            </div>
          )}

          {exactitud && (
            <div className="panel">
              <h2>Exactitud del inventario</h2>
              <p className="nota">
                Diferencias de conteo físico entre {exactitud.desde} y {exactitud.hasta}. Faltantes y
                sobrantes van separados a propósito: netearlos esconde dos errores en una cifra chica.
              </p>
              <div className="indicadores">
                <Indicador titulo="Faltantes" valor={`Bs ${dinero(exactitud.total_faltantes)}`} alerta />
                <Indicador titulo="Sobrantes" valor={`Bs ${dinero(exactitud.total_sobrantes)}`} />
                <Indicador titulo="Ajustes" valor={cantidad(exactitud.total_ajustes)} />
              </div>
              <p className="alerta">
                Antes de presentar estas cifras hay que mirar los ajustes grandes: un solo asiento de
                regularización puede ser casi todo el total y no es mercadería perdida.
              </p>
              <Tabla
                encabezados={["Fecha", "Almacén", "Sentido", "Ajustes", "Importe Bs", "Glosa"]}
                numericas={[3, 4]}
                filas={exactitud.eventos.slice(0, 8).map((e, i) => ({
                  clave: `${e.fecha}-${e.almacen}-${i}`,
                  celdas: [e.fecha, e.almacen_nombre, e.sentido, cantidad(e.ajustes), dinero(e.importe), e.glosa],
                }))} />
            </div>
          )}

          <p className="nota">
            Inventario al costo del ERP, en bolivianos. El movimiento sale del kardex (transacción de
            venta), así que incluye la venta del taller. Los días sin vender se cuentan desde la última
            salida por venta. Almacenes fuera del tablero:{" "}
            {datos.parametros.almacenes_excluidos.map((a) => a.nombre).join(", ")}.
            Generado {datos.parametros.generado.replace("T", " ")}.
          </p>
        </>
      )}
    </Pagina>
  );
}
