import React, { useEffect, useState } from "react";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, useAccion } from "../../components/Pagina.jsx";

const TIPOS = {
  precios: ["Precios", "Columnas del Excel: A código interno, B precio. Actualiza listas 1 y 2 y la moneda (USD); no modifica descuentos."],
  descripciones: ["Descripciones", "Columnas del Excel: A código interno, B descripción."],
  costos: ["Costos", "Columnas del Excel: A código interno, B costo USD. Actualiza el almacén 05494 con el tipo de cambio que indiques."],
};
const FILAS_VISIBLES = 300;
const valor = (v) => (v === null || v === undefined ? "—" : String(v));

export default function Actualizaciones() {
  const [sistema, setSistema] = useState(null);
  const [tipo, setTipo] = useState("precios");
  const [archivo, setArchivo] = useState(null);
  const [tipoCambio, setTipoCambio] = useState("");
  const [plan, setPlan] = useState(null);
  const [confirmado, setConfirmado] = useState(false);
  const [bitacora, setBitacora] = useState([]);
  const accion = useAccion();

  const cargarBitacora = () => analitica.obtener("/actualizaciones/bitacora").then(setBitacora).catch(() => {});
  useEffect(() => {
    analitica.obtener("/sistema").then(setSistema).catch(() => {});
    cargarBitacora();
  }, []);

  function reiniciar() {
    setPlan(null);
    setConfirmado(false);
  }
  const campos = () => (tipo === "costos" ? { tipo_cambio: tipoCambio } : {});
  const previsualizar = () =>
    accion.ejecutar(async () => {
      reiniciar();
      setPlan(await analitica.enviarArchivo(`/actualizaciones/${tipo}/vista-previa`, archivo, campos()));
    });
  const aplicar = () =>
    accion.ejecutar(async () => {
      const r = await analitica.enviarArchivo(`/actualizaciones/${tipo}/aplicar`, archivo, campos());
      setPlan(r);
      setConfirmado(false);
      cargarBitacora();
      accion.setAviso(`Cambios aplicados en ${r.base}: ${r.listas} productos, ${r.registros_afectados} registros modificados.`);
    });

  const habilitada = sistema && sistema.escritura_habilitada;
  const puedeAplicar = plan && !plan.aplicado && plan.con_error === 0 && plan.listas > 0 && habilitada;

  return (
    <Pagina titulo="Actualizaciones" descripcion="Actualización masiva de precios, descripciones y costos desde Excel.">
      <div className="alerta">
        Estas operaciones MODIFICAN el ERP{sistema ? ` (base ${sistema.base})` : ""}. Primero se muestra una vista previa
        con el valor actual y el nuevo; nada cambia hasta que confirmes. Cada aplicación queda en la bitácora.
        {sistema && !habilitada && " En este servidor la aplicación de cambios está deshabilitada: solo puedes ver la vista previa."}
      </div>

      <div className="panel">
        <div className="pestanas">
          {Object.entries(TIPOS).map(([clave, [nombre]]) => (
            <button key={clave} type="button" className={tipo === clave ? "activa" : ""}
              onClick={() => { setTipo(clave); reiniciar(); }}>{nombre}</button>
          ))}
        </div>
        <p className="nota">{TIPOS[tipo][1]} La fila 1 es el encabezado.</p>
        <div className="formulario">
          <label className="ancho">Archivo Excel (.xlsx)
            <input type="file" accept=".xlsx" onChange={(e) => { setArchivo(e.target.files[0] || null); reiniciar(); }} />
          </label>
          {tipo === "costos" && (
            <label>Tipo de cambio (Bs por USD)
              <input value={tipoCambio} onChange={(e) => { setTipoCambio(e.target.value); reiniciar(); }} placeholder="Obligatorio" />
            </label>
          )}
        </div>
        <div className="botones">
          <button type="button" onClick={previsualizar} disabled={accion.ocupado || !archivo}>Ver vista previa</button>
        </div>
        <Mensajes accion={accion} />
      </div>

      {plan && (
        <div className="panel">
          <h2>{plan.aplicado ? "Cambios aplicados" : "Vista previa"} · {TIPOS[plan.tipo][0]} · base {plan.base}</h2>
          <div className="indicadores">
            <div className="indicador"><span>Filas en el Excel</span><strong>{plan.total}</strong></div>
            <div className="indicador"><span>{plan.aplicado ? "Productos actualizados" : "Listas para actualizar"}</span><strong>{plan.listas}</strong></div>
            <div className="indicador"><span>No encontradas</span><strong>{plan.no_encontradas}</strong></div>
            <div className="indicador"><span>Con error</span><strong>{plan.con_error}</strong></div>
          </div>
          {plan.con_error > 0 && <p className="error gestion-error">Corrige las filas con error en el Excel: mientras existan no se puede aplicar ningún cambio.</p>}
          <div className="tabla-scroll">
            <table className="tabla-productos">
              <thead><tr><th>Fila</th><th>Código</th><th>Estado</th><th>Campo</th><th>{plan.aplicado ? "Valor anterior" : "Valor actual"}</th><th>Valor nuevo</th><th>Observación</th></tr></thead>
              <tbody>
                {plan.filas.slice(0, FILAS_VISIBLES).flatMap((f) =>
                  (f.cambios.length ? f.cambios : [null]).map((c, i) => (
                    <tr key={`${f.fila}-${i}`} className={f.estado === "ok" ? "" : "fila-sin-stock"}>
                      <td>{f.fila}</td><td>{f.codigo}</td>
                      <td>{f.estado === "ok" ? "Lista" : f.estado === "error" ? "Error" : "No encontrada"}</td>
                      <td>{c ? c.campo : ""}</td><td>{c ? valor(c.anterior) : ""}</td><td>{c ? valor(c.nuevo) : ""}</td>
                      <td>{f.detalle}</td>
                    </tr>
                  )))}
              </tbody>
            </table>
          </div>
          {plan.filas.length > FILAS_VISIBLES && <p className="nota">Se muestran las primeras {FILAS_VISIBLES} filas de {plan.filas.length}.</p>}
          {puedeAplicar && (
            <>
              <label className="casilla" style={{ marginTop: 14 }}>
                <input type="checkbox" checked={confirmado} onChange={(e) => setConfirmado(e.target.checked)} />
                Revisé la vista previa y quiero modificar {plan.listas} productos en la base {plan.base}.
              </label>
              <div className="botones">
                <button type="button" className="peligro" onClick={aplicar} disabled={accion.ocupado || !confirmado}>
                  Aplicar cambios en el ERP
                </button>
              </div>
            </>
          )}
        </div>
      )}

      <div className="panel">
        <h2>Bitácora de actualizaciones</h2>
        {bitacora.length === 0 ? <p className="nota">Todavía no se aplicó ninguna actualización desde la web.</p> : (
          <div className="tabla-scroll">
            <table className="tabla-productos">
              <thead><tr><th>Fecha</th><th>Usuario</th><th>Tipo</th><th>Base</th><th>Archivo</th>
                <th className="num">Productos</th><th className="num">Registros</th><th>Nota</th></tr></thead>
              <tbody>
                {bitacora.map((b, i) => (
                  <tr key={i}>
                    <td>{String(b.fecha).replace("T", " ")}</td><td>{b.usuario}</td><td>{b.tipo}</td><td>{b.base}</td>
                    <td>{b.archivo}</td><td className="num">{b.listas ?? ""}</td><td className="num">{b.registros_afectados ?? ""}</td>
                    <td>{b.nota || (b.tipo_cambio ? `TC ${b.tipo_cambio}` : "")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Pagina>
  );
}
