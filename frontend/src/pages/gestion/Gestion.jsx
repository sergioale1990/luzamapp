import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { analitica, api } from "../../api.js";
import Pagina, { Mensajes, useAccion } from "../../components/Pagina.jsx";
import { pantallasPermitidas, puede } from "../../permisos.js";

export default function Gestion() {
  const [sistema, setSistema] = useState(null);
  const accion = useAccion();
  const { rol } = api.sesionActual();
  const pantallas = pantallasPermitidas(rol);
  const esAdmin = puede("gestion", rol);

  useEffect(() => {
    if (pantallas.length > 0) accion.ejecutar(() => analitica.obtener("/sistema").then(setSistema));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function probar() {
    accion.ejecutar(async () => {
      const r = await analitica.obtener("/sistema/conexion");
      accion.setAviso(r.mensaje);
    });
  }

  return (
    <Pagina titulo="Inicio" descripcion="Selecciona una herramienta. Solo aparecen las que tu rol puede usar.">
      <div className="panel">
        <h2>Conexión al ERP</h2>
        {sistema && (
          <p>
            Base configurada:{" "}
            <span className={`etiqueta-base ${sistema.base === "orixdbs" ? "" : "pruebas"}`}>
              {sistema.base} {sistema.base === "orixdbs" ? "(trabajo)" : "(pruebas)"}
            </span>{" "}
            · Empresa {sistema.empresa}
            {esAdmin && ` · Actualizaciones masivas: ${sistema.escritura_habilitada ? "habilitadas" : "deshabilitadas"}`}
          </p>
        )}
        {esAdmin && (
          <div className="botones">
            <button type="button" onClick={probar} disabled={accion.ocupado}>Probar conexión SQL Server</button>
          </div>
        )}
        <Mensajes accion={accion} />
      </div>
      <div className="tarjetas-gestion">
        {pantallas.map((p) => (
          <Link key={p.ruta} to={p.ruta} className="tarjeta-gestion">
            <strong>{p.titulo}</strong>
            <span>{p.texto}</span>
          </Link>
        ))}
        <Link to="/lineas" className="tarjeta-gestion">
          <strong>Listas de precios</strong>
          <span>Consulta por línea y PDF para el cliente.</span>
        </Link>
      </div>
    </Pagina>
  );
}
