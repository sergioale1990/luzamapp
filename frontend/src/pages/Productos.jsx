import React, { useEffect, useState } from "react";
import { useParams, useSearchParams, Link } from "react-router-dom";
import { api, parsearFechaUtc } from "../api.js";

/**
 * Lista arrastrable con el mouse (drag-and-drop nativo del navegador, sin
 * dependencias externas) y con flechas subir/bajar como respaldo -- por
 * si el arrastre falla en algun trackpad o se prefiere no usar el mouse.
 * onCambiar recibe el arreglo ya reordenado.
 */
function ListaOrdenable({ items, onCambiar }) {
  const [arrastrando, setArrastrando] = useState(null);

  function mover(desde, hacia) {
    if (hacia < 0 || hacia >= items.length || desde === hacia) return;
    const copia = [...items];
    const [item] = copia.splice(desde, 1);
    copia.splice(hacia, 0, item);
    onCambiar(copia);
  }

  if (items.length === 0) {
    return <p className="lista-ordenable-vacia">No hay nada para ordenar todavía.</p>;
  }

  return (
    <ol className="lista-ordenable">
      {items.map((nombre, i) => (
        <li
          key={nombre}
          className={`item-ordenable${arrastrando === i ? " arrastrando" : ""}`}
          draggable
          onDragStart={() => setArrastrando(i)}
          onDragEnd={() => setArrastrando(null)}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            if (arrastrando !== null) mover(arrastrando, i);
            setArrastrando(null);
          }}
        >
          <span className="asa-arrastre" aria-hidden="true" title="Arrastrar para reordenar">⠿</span>
          <span className="nombre-item-ordenable">{nombre}</span>
          <span className="botones-orden">
            <button type="button" onClick={() => mover(i, i - 1)} disabled={i === 0} aria-label={`Subir ${nombre}`}>↑</button>
            <button type="button" onClick={() => mover(i, i + 1)} disabled={i === items.length - 1} aria-label={`Bajar ${nombre}`}>↓</button>
          </span>
        </li>
      ))}
    </ol>
  );
}

/**
 * Orden de impresión de grupos/subgrupos en el PDF, específico de ESTA
 * línea (cada línea puede tener un "fuerte" distinto que conviene mostrar
 * primero). Solo lo ve y edita un ADMIN; el vendedor no ve esta sección.
 */
function OrdenCatalogoLinea({ lineaId }) {
  const [ordenGrupos, setOrdenGrupos] = useState([]);
  const [guardandoOrdenGrupos, setGuardandoOrdenGrupos] = useState(false);
  const [grupoParaSubgrupos, setGrupoParaSubgrupos] = useState("");
  const [ordenSubgrupos, setOrdenSubgrupos] = useState([]);
  const [guardandoOrdenSubgrupos, setGuardandoOrdenSubgrupos] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    cargarOrdenGrupos();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lineaId]);

  // Ni bien se cargan los grupos de esta línea, se elige el primero para
  // mostrar sus subgrupos por defecto (si todavía no hay ninguno elegido).
  useEffect(() => {
    if (ordenGrupos.length > 0 && !ordenGrupos.includes(grupoParaSubgrupos)) {
      setGrupoParaSubgrupos(ordenGrupos[0]);
    }
  }, [ordenGrupos, grupoParaSubgrupos]);

  useEffect(() => {
    if (grupoParaSubgrupos) cargarOrdenSubgrupos();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [grupoParaSubgrupos, lineaId]);

  function cargarOrdenGrupos() {
    api.obtenerOrdenGrupos(lineaId)
      .then((data) => setOrdenGrupos(data.map((g) => g.nombre)))
      .catch((err) => setError(err.message));
  }

  function cargarOrdenSubgrupos() {
    api.obtenerOrdenSubgrupos(lineaId, grupoParaSubgrupos)
      .then((data) => setOrdenSubgrupos(data.map((s) => s.nombre)))
      .catch((err) => setError(err.message));
  }

  async function guardarOrdenGruposActual() {
    setGuardandoOrdenGrupos(true);
    try {
      const respuesta = await api.guardarOrdenGrupos(lineaId, ordenGrupos);
      if (!respuesta.ok) {
        alert("No se pudo guardar el orden de los grupos.");
      }
    } finally {
      setGuardandoOrdenGrupos(false);
    }
  }

  async function guardarOrdenSubgruposActual() {
    if (!grupoParaSubgrupos) return;
    setGuardandoOrdenSubgrupos(true);
    try {
      const respuesta = await api.guardarOrdenSubgrupos(lineaId, grupoParaSubgrupos, ordenSubgrupos);
      if (!respuesta.ok) {
        alert("No se pudo guardar el orden de los subgrupos.");
      }
    } finally {
      setGuardandoOrdenSubgrupos(false);
    }
  }

  return (
    <section className="tarjeta-orden">
      <h2>Orden de grupos y subgrupos en el PDF de esta línea</h2>
      <p className="ayuda-publicado">
        Arrastrá con el mouse para cambiar el orden en que se imprimen (o usá las flechas). Este orden aplica
        solo a esta línea: cada línea puede tener un orden distinto según cuál sea su fuerte.
      </p>

      {error && <p className="error">{error}</p>}

      <div className="columnas-orden">
        <div>
          <h3>Grupos</h3>
          <ListaOrdenable items={ordenGrupos} onCambiar={setOrdenGrupos} />
          <button onClick={guardarOrdenGruposActual} disabled={guardandoOrdenGrupos || ordenGrupos.length === 0}>
            {guardandoOrdenGrupos ? "Guardando..." : "Guardar orden de grupos"}
          </button>
        </div>

        <div>
          <h3>Subgrupos dentro de un grupo</h3>
          <select value={grupoParaSubgrupos} onChange={(e) => setGrupoParaSubgrupos(e.target.value)}>
            {ordenGrupos.map((g) => (
              <option key={g} value={g}>{g}</option>
            ))}
          </select>
          <ListaOrdenable items={ordenSubgrupos} onCambiar={setOrdenSubgrupos} />
          <button
            onClick={guardarOrdenSubgruposActual}
            disabled={guardandoOrdenSubgrupos || ordenSubgrupos.length === 0}
          >
            {guardandoOrdenSubgrupos ? "Guardando..." : "Guardar orden de subgrupos"}
          </button>
        </div>
      </div>
    </section>
  );
}

export default function Productos() {
  const { lineaId } = useParams();
  const [searchParams] = useSearchParams();
  const lineaNombre = searchParams.get("nombre") || "";
  const { rol } = api.sesionActual();

  const [productos, setProductos] = useState([]);
  const [busqueda, setBusqueda] = useState("");
  const [generando, setGenerando] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    cargar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lineaId, busqueda]);

  function cargar() {
    api.obtenerProductos(lineaId, busqueda)
      .then((data) => {
        setProductos(data);
        setError("");
      })
      .catch((err) => setError(err.message));
  }

  async function eliminarProducto(codigo, descripcion) {
    if (!window.confirm(`¿Eliminar "${descripcion}" del catálogo? Esta acción no se puede deshacer.`)) {
      return;
    }
    const respuesta = await api.eliminarProducto(codigo);
    if (!respuesta.ok) {
      alert("No se pudo eliminar el producto.");
      return;
    }
    cargar();
  }

  async function generarPdf() {
    setGenerando(true);
    try {
      const respuesta = await api.descargarPdf(lineaId, lineaNombre);
      if (!respuesta.ok) {
        alert("No se pudo generar el PDF.");
        return;
      }
      const blob = await respuesta.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `Lista_Precios_${lineaNombre}.pdf`;
      a.click();
      window.URL.revokeObjectURL(url);
    } finally {
      setGenerando(false);
    }
  }

  return (
    <div className="contenedor">
      <header className="encabezado">
        <div>
          <Link to="/lineas">← Volver a líneas</Link>
          <h1>{lineaNombre}</h1>
        </div>
        <button onClick={generarPdf} disabled={generando}>
          {generando ? "Generando..." : "Generar PDF"}
        </button>
      </header>

      <p className="nota-moneda">
        Precios en USD. Se aplica el tipo de cambio del día vigente según el Banco Central de Bolivia (BCB).
      </p>

      <input
        className="buscador"
        placeholder="Buscar por código de fábrica o descripción..."
        value={busqueda}
        onChange={(e) => setBusqueda(e.target.value)}
      />

      {error && <p className="error">No se pudieron cargar los productos: {error}</p>}

      {rol === "ADMIN" && <OrdenCatalogoLinea lineaId={lineaId} />}

      <table className="tabla-productos">
        <thead>
          <tr>
            <th>Imagen</th>
            <th>Código de fábrica</th>
            <th>Descripción</th>
            <th>Precio</th>
            <th>Descuento</th>
            <th>Stock</th>
            <th>Actualizado</th>
            {rol === "ADMIN" && <th></th>}
          </tr>
        </thead>
        <tbody>
          {productos.map((p) => (
            <tr key={p.codigoProducto} className={p.stock === 0 ? "fila-sin-stock" : ""}>
              <td>
                {p.imagenUrl ? <img className="miniatura" src={p.imagenUrl} alt="" /> : "—"}
              </td>
              <td>{p.codigoFabrica}</td>
              <td>
                {p.descripcion}
                {p.moneda && p.moneda !== "USD" && (
                  <span className="alerta-moneda" title="Este precio no está cargado en dólares. Confirmá con administración antes de cotizar.">
                    ⚠ Verificar precio
                  </span>
                )}
              </td>
              <td>{p.precio != null ? p.precio.toFixed(2) : "—"}</td>
              <td>{p.descuento != null ? `${p.descuento.toFixed(2)} %` : "—"}</td>
              <td>{p.stock > 0 ? p.stock : <span className="sin-stock">Sin stock</span>}</td>
              <td>{p.fechaActualizacion ? parsearFechaUtc(p.fechaActualizacion).toLocaleDateString() : "—"}</td>
              {rol === "ADMIN" && (
                <td>
                  <button
                    className="boton-eliminar"
                    onClick={() => eliminarProducto(p.codigoProducto, p.descripcion)}
                    title="Eliminar producto del catálogo"
                  >
                    Eliminar
                  </button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
