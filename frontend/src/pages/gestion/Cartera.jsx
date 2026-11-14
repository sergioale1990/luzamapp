import React, { useEffect, useRef, useState } from "react";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, useAccion } from "../../components/Pagina.jsx";

const SUCURSALES = { TARIJA: "Tarija", SUCRE: "Sucre", "LA PAZ": "La Paz" };
const NUEVO_DISTRIBUIDOR = { codigo: "", nombre: "", ciudad: "", asesor_id: "", observacion: "" };
const NUEVO_ASESOR = { nombre: "", sucursal: "TARIJA", codigo_vendedor: "" };

export default function Cartera() {
  const [datos, setDatos] = useState(null);
  const [edicion, setEdicion] = useState(null);       // distribuidor en edición
  const [asesorEdicion, setAsesorEdicion] = useState(null);
  const [nuevo, setNuevo] = useState(NUEVO_DISTRIBUIDOR);
  const [nuevoAsesor, setNuevoAsesor] = useState(NUEVO_ASESOR);
  const [conciliacion, setConciliacion] = useState(null);
  const [busqueda, setBusqueda] = useState("");
  const accion = useAccion();
  const temporizador = useRef(null);
  const formulario = useRef(null);

  const cargar = async () => {
    const r = await analitica.obtener("/cartera");
    setDatos(r);
    clearTimeout(temporizador.current);
    if (r.carga.en_curso) temporizador.current = setTimeout(() => cargar().catch(() => {}), 5000);
  };
  useEffect(() => {
    accion.ejecutar(cargar);
    return () => clearTimeout(temporizador.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const guardar = (peticion, mensaje) => accion.ejecutar(async () => { await peticion(); await cargar(); }, mensaje);
  const actualizarDatos = () => guardar(() => analitica.enviar("/cartera/actualizar-datos", {}),
    "Actualización iniciada: lee las ventas del ERP y puede tardar unos minutos. Esta pantalla avisa cuando termina.");
  const guardarDistribuidor = () => guardar(async () => {
    await analitica.enviar(`/cartera/distribuidores/${edicion.codigo}`, { ...edicion, asesor_id: Number(edicion.asesor_id) }, "PUT");
    setEdicion(null);
  }, "Distribuidor guardado.");
  const alternar = (d) => guardar(() => analitica.enviar(`/cartera/distribuidores/${d.codigo}`, { ...d, activo: !d.activo }, "PUT"),
    d.activo ? `${d.nombre} sale del tablero (se conserva su historial).` : `${d.nombre} vuelve al tablero.`);
  const crearDistribuidor = (e) => {
    e.preventDefault();
    guardar(async () => {
      await analitica.enviar("/cartera/distribuidores", { ...nuevo, asesor_id: Number(nuevo.asesor_id) });
      setNuevo(NUEVO_DISTRIBUIDOR);
      setConciliacion(null);
    }, "Distribuidor agregado. Sus ventas aparecerán en el tablero tras la próxima actualización de datos.");
  };
  const guardarAsesor = () => guardar(async () => {
    await analitica.enviar(`/cartera/asesores/${asesorEdicion.id}`, asesorEdicion, "PUT");
    setAsesorEdicion(null);
  }, "Asesor guardado.");
  const crearAsesor = (e) => {
    e.preventDefault();
    guardar(async () => { await analitica.enviar("/cartera/asesores", nuevoAsesor); setNuevoAsesor(NUEVO_ASESOR); }, "Asesor agregado.");
  };
  const conciliar = () => accion.ejecutar(async () => setConciliacion(await analitica.obtener("/cartera/conciliacion")));
  const prellenar = (c) => {
    setNuevo({ ...NUEVO_DISTRIBUIDOR, codigo: c.codigo, nombre: c.nombre });
    if (formulario.current) formulario.current.scrollIntoView({ behavior: "smooth" });
  };

  const asesoresActivos = datos ? datos.asesores.filter((a) => a.activo) : [];
  const texto = busqueda.trim().toLowerCase();
  const distribuidores = datos
    ? datos.distribuidores.filter((d) => !texto || `${d.nombre} ${d.codigo} ${d.ciudad} ${d.asesor}`.toLowerCase().includes(texto))
    : [];
  const carga = datos && datos.carga;
  const selectorAsesor = (valor, cambiar) => (
    <select value={valor} onChange={(e) => cambiar(e.target.value)} required>
      <option value="">Elegir…</option>
      {asesoresActivos.map((a) => <option key={a.id} value={a.id}>{a.nombre} — {SUCURSALES[a.sucursal]}</option>)}
    </select>
  );

  return (
    <Pagina titulo="Cartera de distribuidores"
      descripcion="Qué asesor, ciudad y sucursal atiende a cada distribuidor. Se guarda en este sistema; no modifica el ERP.">
      <Mensajes accion={accion} />

      {carga && (
        <div className="panel">
          <h2>Datos del tablero</h2>
          <p>
            {carga.ultima_correcta
              ? `Última actualización correcta: ${carga.ultima_correcta.fin.replace("T", " ")} · ${carga.ultima_correcta.mensaje} Historia desde ${carga.ultima_correcta.desde}.`
              : "Todavía no se cargaron ventas desde el ERP."}
          </p>
          {carga.ultima && carga.ultima.estado === "ERROR" && (
            <p className="error gestion-error">La última actualización ({carga.ultima.inicio.replace("T", " ")}) falló: {carga.ultima.mensaje}</p>
          )}
          {carga.en_curso && <p className="gestion-ocupado">Actualización en curso…</p>}
          <div className="botones">
            <button type="button" onClick={actualizarDatos} disabled={accion.ocupado || carga.en_curso}>Actualizar datos ahora</button>
          </div>
          <p className="nota">
            El tablero se actualiza solo cada noche. Usa este botón después de cambiar la cartera si no quieres esperar.
            Consulta el ERP (solo lectura); de preferencia fuera del horario de mayor uso.
          </p>
        </div>
      )}

      {datos && (
        <>
          <div className="panel">
            <h2>Asesores ({datos.asesores.length})</h2>
            <p className="nota">
              La sucursal de un distribuidor es siempre la de su asesor. El código de vendedor del ERP es opcional:
              sirve para mostrar el nombre del asesor en "Quién le vendió" dentro de la ficha de cada distribuidor.
            </p>
            <table className="tabla-productos editable" style={{ maxWidth: 820 }}>
              <thead><tr><th>Asesor</th><th>Sucursal</th><th>Código vendedor ERP</th><th>Estado</th><th></th></tr></thead>
              <tbody>
                {datos.asesores.map((a) => (asesorEdicion && asesorEdicion.id === a.id ? (
                  <tr key={a.id}>
                    <td><input value={asesorEdicion.nombre} onChange={(e) => setAsesorEdicion({ ...asesorEdicion, nombre: e.target.value })} /></td>
                    <td>
                      <select value={asesorEdicion.sucursal} onChange={(e) => setAsesorEdicion({ ...asesorEdicion, sucursal: e.target.value })}>
                        {Object.entries(SUCURSALES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                      </select>
                    </td>
                    <td><input value={asesorEdicion.codigo_vendedor || ""} onChange={(e) => setAsesorEdicion({ ...asesorEdicion, codigo_vendedor: e.target.value })} /></td>
                    <td>
                      <label className="casilla"><input type="checkbox" checked={asesorEdicion.activo}
                        onChange={(e) => setAsesorEdicion({ ...asesorEdicion, activo: e.target.checked })} />Activo</label>
                    </td>
                    <td><div className="botones" style={{ margin: 0 }}>
                      <button type="button" onClick={guardarAsesor} disabled={accion.ocupado}>Guardar</button>
                      <button type="button" className="boton-secundario-accion" onClick={() => setAsesorEdicion(null)}>Cancelar</button>
                    </div></td>
                  </tr>
                ) : (
                  <tr key={a.id} className={a.activo ? "" : "fila-sin-stock"}>
                    <td>{a.nombre}</td><td>{SUCURSALES[a.sucursal]}</td><td>{a.codigo_vendedor || "—"}</td>
                    <td>{a.activo ? "Activo" : "Inactivo"}</td>
                    <td><button type="button" className="boton-secundario-accion" onClick={() => setAsesorEdicion({ ...a })}>Editar</button></td>
                  </tr>
                )))}
              </tbody>
            </table>
            <form className="formulario" style={{ marginTop: 12 }} onSubmit={crearAsesor}>
              <label>Nuevo asesor<input value={nuevoAsesor.nombre} onChange={(e) => setNuevoAsesor({ ...nuevoAsesor, nombre: e.target.value })} required /></label>
              <label>Sucursal
                <select value={nuevoAsesor.sucursal} onChange={(e) => setNuevoAsesor({ ...nuevoAsesor, sucursal: e.target.value })}>
                  {Object.entries(SUCURSALES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
              <label>Código vendedor ERP (opcional)
                <input value={nuevoAsesor.codigo_vendedor} onChange={(e) => setNuevoAsesor({ ...nuevoAsesor, codigo_vendedor: e.target.value })} />
              </label>
              <button type="submit" disabled={accion.ocupado}>Agregar asesor</button>
            </form>
          </div>

          <div className="panel">
            <h2>Distribuidores ({datos.distribuidores.filter((d) => d.activo).length} activos de {datos.distribuidores.length})</h2>
            <input className="buscador" placeholder="Buscar por nombre, código, ciudad o asesor" value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
            <div className="tabla-scroll" style={{ maxHeight: 560 }}>
              <table className="tabla-productos editable">
                <thead><tr><th>Código</th><th>Distribuidor</th><th>Ciudad</th><th>Asesor</th><th>Sucursal</th><th>Observación</th><th></th></tr></thead>
                <tbody>
                  {distribuidores.map((d) => (edicion && edicion.codigo === d.codigo ? (
                    <tr key={d.codigo}>
                      <td>{d.codigo}</td>
                      <td><input value={edicion.nombre} onChange={(e) => setEdicion({ ...edicion, nombre: e.target.value })} /></td>
                      <td><input value={edicion.ciudad} onChange={(e) => setEdicion({ ...edicion, ciudad: e.target.value })} /></td>
                      <td>{selectorAsesor(edicion.asesor_id, (v) => setEdicion({ ...edicion, asesor_id: v }))}</td>
                      <td>{SUCURSALES[(asesoresActivos.find((a) => String(a.id) === String(edicion.asesor_id)) || {}).sucursal] || "—"}</td>
                      <td><input value={edicion.observacion || ""} onChange={(e) => setEdicion({ ...edicion, observacion: e.target.value })} /></td>
                      <td><div className="botones" style={{ margin: 0 }}>
                        <button type="button" onClick={guardarDistribuidor} disabled={accion.ocupado || !edicion.asesor_id}>Guardar</button>
                        <button type="button" className="boton-secundario-accion" onClick={() => setEdicion(null)}>Cancelar</button>
                      </div></td>
                    </tr>
                  ) : (
                    <tr key={d.codigo} className={d.activo ? "" : "fila-sin-stock"}>
                      <td>{d.codigo}</td><td>{d.nombre}{!d.activo && <span className="sub">Fuera del tablero</span>}</td>
                      <td>{d.ciudad}</td><td>{d.asesor}</td><td>{SUCURSALES[d.sucursal]}</td><td>{d.observacion || ""}</td>
                      <td><div className="botones" style={{ margin: 0 }}>
                        <button type="button" className="boton-secundario-accion" onClick={() => setEdicion({ ...d })}>Editar</button>
                        <button type="button" className={d.activo ? "boton-eliminar" : "boton-secundario-accion"} onClick={() => alternar(d)}
                          disabled={accion.ocupado}>{d.activo ? "Quitar" : "Reactivar"}</button>
                      </div></td>
                    </tr>
                  )))}
                </tbody>
              </table>
            </div>

            <form className="formulario" style={{ marginTop: 16 }} onSubmit={crearDistribuidor} ref={formulario}>
              <label>Código de cliente (ERP)<input value={nuevo.codigo} onChange={(e) => setNuevo({ ...nuevo, codigo: e.target.value })} required /></label>
              <label className="ancho">Nombre<input value={nuevo.nombre} onChange={(e) => setNuevo({ ...nuevo, nombre: e.target.value })} required /></label>
              <label>Ciudad<input value={nuevo.ciudad} onChange={(e) => setNuevo({ ...nuevo, ciudad: e.target.value })} required /></label>
              <label>Asesor{selectorAsesor(nuevo.asesor_id, (v) => setNuevo({ ...nuevo, asesor_id: v }))}</label>
              <button type="submit" disabled={accion.ocupado}>Agregar distribuidor</button>
            </form>
          </div>

          <div className="panel">
            <h2>Comparar con el ERP</h2>
            <p className="nota">Revisa qué clientes tienen hoy lista 2 en el ERP y no están en la cartera, y al revés. Útil mientras se limpia el ERP.</p>
            <div className="botones"><button type="button" onClick={conciliar} disabled={accion.ocupado}>Comparar ahora</button></div>
            {conciliacion && (
              <>
                <p>{conciliacion.lista2_en_erp} clientes con lista 2 en el ERP · {conciliacion.en_cartera} distribuidores activos en la cartera.</p>
                <h2>Con lista 2 en el ERP y sin clasificar aquí ({conciliacion.sin_clasificar.length})</h2>
                {conciliacion.sin_clasificar.length === 0 ? <p className="nota">Ninguno.</p> : (
                  <div className="tabla-scroll" style={{ maxHeight: 300 }}>
                    <table className="tabla-productos">
                      <tbody>
                        {conciliacion.sin_clasificar.map((c) => (
                          <tr key={c.codigo}><td>{c.codigo}</td><td>{c.nombre}</td>
                            <td><button type="button" className="boton-secundario-accion" onClick={() => prellenar(c)}>Agregar a la cartera</button></td></tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <h2 style={{ marginTop: 16 }}>En la cartera pero sin lista 2 en el ERP ({conciliacion.sin_lista2.length})</h2>
                {conciliacion.sin_lista2.length === 0 ? <p className="nota">Ninguno.</p> : (
                  <p>{conciliacion.sin_lista2.map((c) => `${c.nombre} (${c.codigo})`).join(" · ")}</p>
                )}
              </>
            )}
          </div>
        </>
      )}
    </Pagina>
  );
}
