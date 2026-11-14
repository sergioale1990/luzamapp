import React, { useState } from "react";
import { api } from "../api.js";
import Pagina, { Mensajes, useAccion } from "../components/Pagina.jsx";
import { nombreRol } from "../permisos.js";

export default function Cuenta() {
  const { nombre, rol } = api.sesionActual();
  const [actual, setActual] = useState("");
  const [nueva, setNueva] = useState("");
  const [repetida, setRepetida] = useState("");
  const accion = useAccion();

  function guardar(e) {
    e.preventDefault();
    if (nueva !== repetida) {
      accion.setAviso("");
      accion.setError("La contraseña nueva y su repetición no coinciden.");
      return;
    }
    accion.ejecutar(async () => {
      await api.cambiarMiPassword(actual, nueva);
      setActual("");
      setNueva("");
      setRepetida("");
    }, "Contraseña actualizada. Úsala la próxima vez que ingreses.");
  }

  return (
    <Pagina titulo="Mi cuenta" descripcion={`${nombre} · Rol: ${nombreRol(rol)}`}>
      <form className="panel" style={{ maxWidth: 420 }} onSubmit={guardar}>
        <h2>Cambiar contraseña</h2>
        <div className="formulario" style={{ flexDirection: "column", alignItems: "stretch" }}>
          <label>Contraseña actual
            <input type="password" value={actual} onChange={(e) => setActual(e.target.value)} required autoComplete="current-password" />
          </label>
          <label>Contraseña nueva (mínimo 8 caracteres)
            <input type="password" value={nueva} onChange={(e) => setNueva(e.target.value)} required minLength={8} autoComplete="new-password" />
          </label>
          <label>Repetir contraseña nueva
            <input type="password" value={repetida} onChange={(e) => setRepetida(e.target.value)} required minLength={8} autoComplete="new-password" />
          </label>
        </div>
        <div className="botones">
          <button type="submit" disabled={accion.ocupado}>Guardar contraseña</button>
        </div>
        <Mensajes accion={accion} />
      </form>
    </Pagina>
  );
}
