import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, parsearFechaUtc } from "../api.js";

/**
 * Caja de carga de imagen: acepta tanto elegir un archivo (clic, abre el
 * selector nativo) como pegar una captura de pantalla copiada al
 * portapapeles (Ctrl+V con la caja enfocada). Pensado para el flujo real
 * de uso: sacar una captura, recortarla, y pegarla directo sin pasar por
 * guardar el archivo primero.
 */
function CeldaImagen({ codigo, imagenUrl, onSubir }) {
  const inputRef = useRef(null);

  function manejarArchivo(archivo) {
    if (archivo) onSubir(codigo, archivo);
  }

  function manejarPegado(evento) {
    const items = evento.clipboardData ? Array.from(evento.clipboardData.items) : [];
    const itemImagen = items.find((item) => item.type.startsWith("image/"));
    if (itemImagen) {
      evento.preventDefault();
      manejarArchivo(itemImagen.getAsFile());
    }
  }

  return (
    <div>
      {imagenUrl && <img className="miniatura" src={imagenUrl} alt="" />}
      <div
        className="zona-imagen"
        tabIndex={0}
        role="button"
        onClick={() => inputRef.current?.click()}
        onPaste={manejarPegado}
        title="Clic para elegir un archivo, o hacé clic acá y pegá con Ctrl+V una captura copiada"
      >
        Elegir archivo o pegar (Ctrl+V)
      </div>
      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg"
        style={{ display: "none" }}
        onChange={(e) => manejarArchivo(e.target.files[0])}
      />
    </div>
  );
}

export default function Admin() {
  const [lineas, setLineas] = useState([]);
  const [lineaId, setLineaId] = useState(null);
  const [productos, setProductos] = useState([]);
  const [busqueda, setBusqueda] = useState("");
  const [filtroPublicado, setFiltroPublicado] = useState(""); // "" = todos, "true" = agregados, "false" = aun no agregados
  const [seleccionados, setSeleccionados] = useState(new Set());
  const [estadoSync, setEstadoSync] = useState(null);
  const [sincronizando, setSincronizando] = useState(false);
  const [aplicandoLote, setAplicandoLote] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.obtenerLineas()
      .then((data) => {
        setLineas(data);
        if (data.length > 0) setLineaId(data[0].id);
      })
      .catch((err) => setError(err.message));
    cargarEstadoSync();
  }, []);

  useEffect(() => {
    if (lineaId) cargarProductos();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lineaId, busqueda, filtroPublicado]);

  function cargarProductos() {
    const publicado = filtroPublicado === "" ? undefined : filtroPublicado === "true";
    api.obtenerProductosAdmin(lineaId, busqueda, publicado)
      .then((data) => {
        setProductos(data);
        setSeleccionados(new Set());
        setError("");
      })
      .catch((err) => setError(err.message));
  }

  function cargarEstadoSync() {
    api.estadoSincronizacion().then(setEstadoSync).catch((err) => setError(err.message));
  }

  async function togglePublicado(codigo, publicadoActual) {
    await api.togglePublicado(codigo, !publicadoActual);
    cargarProductos();
  }

  async function subirImagen(codigo, archivo) {
    if (!archivo) return;
    const respuesta = await api.subirImagen(codigo, archivo);
    if (!respuesta.ok) {
      alert("No se pudo subir la imagen (verificar formato JPG/PNG y tamaño máximo 2 MB).");
      return;
    }
    cargarProductos();
  }

  async function sincronizarAhora() {
    setSincronizando(true);
    try {
      const respuesta = await api.dispararSincronizacion();
      if (!respuesta.ok) {
        const texto = await respuesta.text();
        alert(`No se pudo sincronizar: ${texto}`);
        return;
      }
      await cargarEstadoSync();
      cargarProductos();
    } finally {
      setSincronizando(false);
    }
  }

  function toggleSeleccion(codigo) {
    setSeleccionados((actual) => {
      const nuevo = new Set(actual);
      if (nuevo.has(codigo)) nuevo.delete(codigo);
      else nuevo.add(codigo);
      return nuevo;
    });
  }

  function toggleSeleccionarTodos() {
    setSeleccionados((actual) =>
      actual.size === productos.length ? new Set() : new Set(productos.map((p) => p.codigoProducto))
    );
  }

  async function aplicarPublicadoALoteSeleccionado(publicado) {
    if (seleccionados.size === 0) return;
    setAplicandoLote(true);
    try {
      const respuesta = await api.publicarLote(Array.from(seleccionados), publicado);
      if (!respuesta.ok) {
        alert("No se pudo actualizar la selección.");
        return;
      }
      cargarProductos();
    } finally {
      setAplicandoLote(false);
    }
  }

  const todosSeleccionados = productos.length > 0 && seleccionados.size === productos.length;

  return (
    <div className="contenedor">
      <header className="encabezado">
        <div>
          <Link to="/lineas">← Volver a líneas</Link>
          <h1>Panel de administración</h1>
        </div>
      </header>

      {error && <p className="error">{error}</p>}

      <section className="tarjeta-sync">
        <h2>Sincronización de precios</h2>
        {estadoSync && (
          <p>
            Último estado: <strong>{estadoSync.estado}</strong>
            {estadoSync.fin && ` — ${parsearFechaUtc(estadoSync.fin).toLocaleString()}`}
            {estadoSync.productosActualizados != null &&
              ` — ${estadoSync.productosActualizados} productos actualizados`}
          </p>
        )}
        <button onClick={sincronizarAhora} disabled={sincronizando}>
          {sincronizando ? "Sincronizando..." : "Sincronizar precios ahora"}
        </button>
      </section>

      <section>
        <h2>Productos por línea</h2>
        <p className="ayuda-publicado">
          Un producto recién sincronizado no aparece para los vendedores hasta que lo publiques acá.
          Seleccioná varios con los checkboxes y usá los botones de abajo para publicar u ocultar en lote.
        </p>
        <p className="nota-moneda">
          Precios en USD. Se aplica el tipo de cambio del día vigente según el Banco Central de Bolivia (BCB).
        </p>

        <select value={lineaId || ""} onChange={(e) => setLineaId(Number(e.target.value))}>
          {lineas.map((l) => (
            <option key={l.id} value={l.id}>{l.nombre}</option>
          ))}
        </select>

        <input
          className="buscador"
          placeholder="Buscar por código de fábrica o descripción..."
          value={busqueda}
          onChange={(e) => setBusqueda(e.target.value)}
        />

        <select value={filtroPublicado} onChange={(e) => setFiltroPublicado(e.target.value)}>
          <option value="">Todos los productos</option>
          <option value="true">Ya agregados al catálogo</option>
          <option value="false">Aún no agregados al catálogo</option>
        </select>

        <div className="barra-acciones-lote">
          <span>{seleccionados.size} seleccionado(s) de {productos.length}</span>
          <button
            onClick={() => aplicarPublicadoALoteSeleccionado(true)}
            disabled={seleccionados.size === 0 || aplicandoLote}
          >
            Publicar seleccionados
          </button>
          <button
            className="boton-secundario-accion"
            onClick={() => aplicarPublicadoALoteSeleccionado(false)}
            disabled={seleccionados.size === 0 || aplicandoLote}
          >
            Despublicar seleccionados
          </button>
        </div>

        <table className="tabla-productos">
          <thead>
            <tr>
              <th>
                <input type="checkbox" checked={todosSeleccionados} onChange={toggleSeleccionarTodos} />
              </th>
              <th>Publicado</th>
              <th>Código de fábrica</th>
              <th>Descripción</th>
              <th>Precio</th>
              <th>Descuento</th>
              <th>Stock</th>
              <th>Imagen</th>
            </tr>
          </thead>
          <tbody>
            {productos.map((p) => (
              <tr key={p.codigoProducto}>
                <td>
                  <input
                    type="checkbox"
                    checked={seleccionados.has(p.codigoProducto)}
                    onChange={() => toggleSeleccion(p.codigoProducto)}
                  />
                </td>
                <td>
                  <input
                    type="checkbox"
                    checked={p.publicado}
                    onChange={() => togglePublicado(p.codigoProducto, p.publicado)}
                  />
                </td>
                <td>{p.codigoFabrica}</td>
                <td>
                  {p.descripcion}
                  {p.moneda && p.moneda !== "USD" && (
                    <span className="alerta-moneda" title={`Este producto llegó del ERP con código de moneda "${p.moneda}", no USD. Verificar el precio antes de publicar.`}>
                      ⚠ Verificar moneda ({p.moneda})
                    </span>
                  )}
                </td>
                <td>{p.precio != null ? p.precio.toFixed(2) : "—"}</td>
                <td>{p.descuento != null ? `${p.descuento.toFixed(2)} %` : "—"}</td>
                <td>{p.stock > 0 ? p.stock : <span className="sin-stock">Sin stock</span>}</td>
                <td>
                  <CeldaImagen codigo={p.codigoProducto} imagenUrl={p.imagenUrl} onSubir={subirImagen} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
