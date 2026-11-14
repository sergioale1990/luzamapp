import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { api } from "../api.js";

import { nombreRol, pantallasPermitidas, puede } from "../permisos.js";

// Marco comun de las pantallas de gestion: menu lateral + titulo. El menu
// solo muestra lo que el rol del usuario puede abrir.
export default function Pagina({ titulo, descripcion, children }) {
  const { nombre, rol } = api.sesionActual();
  const navigate = useNavigate();

  function salir() {
    api.cerrarSesion();
    navigate("/login");
  }

  return (
    <div className="gestion">
      <nav className="gestion-menu">
        <div className="gestion-marca">LUZAM</div>
        <div className="gestion-submarca">GESTIÓN Y REPORTES</div>
        <NavLink to="/gestion" end className="gestion-enlace">Inicio</NavLink>
        {pantallasPermitidas(rol).map((p) => (
          <NavLink key={p.ruta} to={p.ruta} className="gestion-enlace">{p.titulo}</NavLink>
        ))}
        <div className="gestion-separador" />
        <NavLink to="/lineas" className="gestion-enlace">Listas de precios</NavLink>
        {puede("admin", rol) && <NavLink to="/admin" className="gestion-enlace">Panel catálogo</NavLink>}
        <div className="gestion-usuario">
          {nombre} · {nombreRol(rol)}
          <NavLink to="/cuenta" className="boton-enlace">Mi contraseña</NavLink>
          <button type="button" className="boton-enlace" onClick={salir}>Cerrar sesión</button>
        </div>
      </nav>
      <main className="gestion-contenido">
        <h1>{titulo}</h1>
        {descripcion && <p className="gestion-descripcion">{descripcion}</p>}
        {children}
      </main>
    </div>
  );
}

const formatoNumero = new Intl.NumberFormat("es-BO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const formatoEntero = new Intl.NumberFormat("es-BO", { maximumFractionDigits: 4 });

export const dinero = (valor) => (valor === null || valor === undefined ? "" : formatoNumero.format(valor));
export const cantidad = (valor) => (valor === null || valor === undefined ? "" : formatoEntero.format(valor));
export const porcentaje = (valor, decimales = 2) =>
  valor === null || valor === undefined ? "n.a." : `${(valor * 100).toFixed(decimales)} %`;

export function hoy() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
export const inicioDeAnio = () => `${new Date().getFullYear()}-01-01`;
export const inicioDeMes = () => `${hoy().slice(0, 8)}01`;

// Ejecuta una accion asincrona mostrando "ocupado" y el error si falla.
export function useAccion() {
  const [ocupado, setOcupado] = React.useState(false);
  const [error, setError] = React.useState("");
  const [aviso, setAviso] = React.useState("");

  async function ejecutar(accion, mensajeOk = "") {
    setOcupado(true);
    setError("");
    setAviso("");
    try {
      const resultado = await accion();
      if (mensajeOk) setAviso(mensajeOk);
      return resultado;
    } catch (err) {
      setError(err.message || "Ocurrió un error.");
      return undefined;
    } finally {
      setOcupado(false);
    }
  }
  return { ocupado, error, aviso, ejecutar, setAviso, setError };
}

export function Mensajes({ accion }) {
  return (
    <>
      {accion.ocupado && <p className="gestion-ocupado">Procesando… las consultas al ERP pueden tardar.</p>}
      {accion.error && <p className="error gestion-error">{accion.error}</p>}
      {accion.aviso && <p className="gestion-aviso">{accion.aviso}</p>}
    </>
  );
}
