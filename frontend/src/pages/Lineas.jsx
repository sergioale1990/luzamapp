import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { nombreRol, pantallasPermitidas, puede } from "../permisos.js";

export default function Lineas() {
  const [lineas, setLineas] = useState([]);
  const [error, setError] = useState("");
  const { nombre, rol } = api.sesionActual();

  useEffect(() => {
    api.obtenerLineas()
      .then(setLineas)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div className="contenedor">
      <header className="encabezado">
        <h1>Líneas comerciales</h1>
        <div>
          <span>Hola, {nombre} ({nombreRol(rol)})</span>
          {/* El administrador entra al menú completo; ventas y gerencia ven
              directamente el reporte que les corresponde. */}
          {puede("gestion", rol)
            ? <Link className="boton-secundario" to="/gestion">Gestión y reportes</Link>
            : pantallasPermitidas(rol).map((p) => (
                <Link key={p.ruta} className="boton-secundario" to={p.ruta}>{p.titulo}</Link>
              ))}
          {puede("admin", rol) && <Link className="boton-secundario" to="/admin">Panel admin</Link>}
          <Link className="boton-secundario" to="/cuenta">Mi contraseña</Link>
          <Link className="boton-secundario" to="/login" onClick={() => api.cerrarSesion()}>Salir</Link>
        </div>
      </header>

      {error && <p className="error">No se pudieron cargar las líneas: {error}</p>}

      <div className="grilla-lineas">
        {lineas.map((linea) => (
          <Link key={linea.id} className="tarjeta-linea" to={`/lineas/${linea.id}/productos?nombre=${encodeURIComponent(linea.nombre)}`}>
            {linea.nombre}
          </Link>
        ))}
      </div>
    </div>
  );
}
