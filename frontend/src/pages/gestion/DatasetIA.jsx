import React, { useEffect, useRef, useState } from "react";
import { analitica } from "../../api.js";
import Pagina, { Mensajes, hoy, useAccion } from "../../components/Pagina.jsx";

function ayer() {
  const d = new Date();
  d.setDate(d.getDate() - 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export default function DatasetIA() {
  const [codigos, setCodigos] = useState("");
  const [desde, setDesde] = useState(`${new Date().getFullYear() - 5}-01-01`);
  const [hasta, setHasta] = useState(ayer());
  const [trabajo, setTrabajo] = useState(null);
  const accion = useAccion();
  const temporizador = useRef(null);

  useEffect(() => () => clearTimeout(temporizador.current), []);

  function seguir(id) {
    temporizador.current = setTimeout(async () => {
      try {
        const estado = await analitica.obtener(`/trabajos/${id}`);
        setTrabajo(estado);
        if (estado.estado === "en_curso") seguir(id);
      } catch (err) {
        setTrabajo({ id, estado: "error", mensaje: err.message });
      }
    }, 2000);
  }

  const iniciar = () =>
    accion.ejecutar(async () => {
      const r = await analitica.enviar("/dataset-ia", { codigos, desde, hasta });
      setTrabajo({ id: r.id, estado: "en_curso", mensaje: `Iniciando extracción de ${r.productos} productos…` });
      seguir(r.id);
    });
  const descargar = () =>
    accion.ejecutar(() => analitica.descargar(`/trabajos/${trabajo.id}/archivo`, null, "dataset_ia_luzam.xlsx"));
  const enCurso = trabajo && trabajo.estado === "en_curso";

  return (
    <Pagina titulo="Dataset IA" descripcion="Extrae ventas e inventario global para el proyecto de IA.">
      <div className="panel">
        <div className="formulario">
          <label className="ancho">Códigos internos (uno por línea, separados por comas o espacios)
            <textarea value={codigos} onChange={(e) => setCodigos(e.target.value)} placeholder="7237, 8000, 9000" />
          </label>
        </div>
        <div className="formulario">
          <label>Desde<input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} /></label>
          <label>Hasta<input type="date" value={hasta} max={hoy()} onChange={(e) => setHasta(e.target.value)} /></label>
        </div>
        <p className="nota">
          Empresa 98101 · Todos los almacenes · Solo consultas de lectura.{"\n"}
          El saldo inicial usa los movimientos anteriores al período. Las ventas se cotejan con su cabecera.{"\n"}
          La fecha final debe ser anterior a hoy. Máximo 1000 productos por archivo. La extracción corre en
          segundo plano: puedes esperar en esta pantalla hasta que aparezca la descarga.
        </p>
        <div className="botones">
          <button type="button" onClick={iniciar} disabled={accion.ocupado || enCurso || !codigos.trim()}>
            Generar dataset
          </button>
          {trabajo && trabajo.estado === "terminado" && (
            <button type="button" className="boton-secundario-accion" onClick={descargar} disabled={accion.ocupado}>
              Descargar Excel
            </button>
          )}
        </div>
        <Mensajes accion={accion} />
        {trabajo && (
          <p className={trabajo.estado === "error" ? "error gestion-error" : "gestion-aviso"}>
            {enCurso ? "En curso · " : ""}{trabajo.mensaje}
          </p>
        )}
      </div>
    </Pagina>
  );
}
