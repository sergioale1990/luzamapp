import React, { useEffect, useState } from "react";
import { api } from "../../api.js";
import Pagina, { Mensajes, useAccion } from "../../components/Pagina.jsx";
import { ROLES } from "../../permisos.js";

const ALCANCE = {
  ADMIN: "Acceso total: catálogo, todos los reportes, actualizaciones y usuarios.",
  VENTAS: "Listas de precios y comparativos de gestiones.",
  GERENCIA: "Listas de precios y reportes de distribuidores.",
};
const NUEVO = { usuario: "", nombre: "", rol: "VENTAS", password: "" };

export default function Usuarios() {
  const [usuarios, setUsuarios] = useState([]);
  const [nuevo, setNuevo] = useState(NUEVO);
  const [edicion, setEdicion] = useState(null); // { id, nombre, rol, activo }
  const [clave, setClave] = useState(null); // { id, usuario, valor }
  const accion = useAccion();
  const sesion = api.sesionActual();

  const cargar = () => api.listarUsuarios().then(setUsuarios);
  useEffect(() => {
    accion.ejecutar(cargar);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function crear(e) {
    e.preventDefault();
    accion.ejecutar(async () => {
      const creado = await api.crearUsuario(nuevo);
      setNuevo(NUEVO);
      await cargar();
      accion.setAviso(`Usuario ${creado.usuario} creado. Entrégale su contraseña inicial y pídele que la cambie en "Mi contraseña".`);
    });
  }

  const guardarEdicion = () =>
    accion.ejecutar(async () => {
      await api.actualizarUsuario(edicion.id, { nombre: edicion.nombre, rol: edicion.rol, activo: edicion.activo });
      setEdicion(null);
      await cargar();
    }, "Cambios guardados. Si cambiaste el rol, se aplica cuando ese usuario vuelva a iniciar sesión.");

  const alternarActivo = (u) =>
    accion.ejecutar(async () => {
      await api.actualizarUsuario(u.id, { nombre: u.nombre, rol: u.rol, activo: !u.activo });
      await cargar();
    }, u.activo ? `${u.usuario} ya no podrá iniciar sesión.` : `${u.usuario} puede volver a ingresar.`);

  const guardarClave = () =>
    accion.ejecutar(async () => {
      await api.restablecerPassword(clave.id, clave.valor);
      const usuario = clave.usuario;
      setClave(null);
      accion.setAviso(`Contraseña de ${usuario} restablecida.`);
    });

  return (
    <Pagina titulo="Usuarios" descripcion="Altas, roles y contraseñas. Solo los administradores ven esta pantalla.">
      <div className="panel">
        <h2>Qué puede ver cada rol</h2>
        <table className="tabla-productos" style={{ maxWidth: 760 }}>
          <tbody>
            {Object.entries(ROLES).map(([clave_, nombre]) => (
              <tr key={clave_}><td><strong>{nombre}</strong></td><td>{ALCANCE[clave_]}</td></tr>
            ))}
          </tbody>
        </table>
      </div>

      <form className="panel" onSubmit={crear}>
        <h2>Nuevo usuario</h2>
        <div className="formulario">
          <label>Usuario (para ingresar)
            <input value={nuevo.usuario} onChange={(e) => setNuevo({ ...nuevo, usuario: e.target.value })} required minLength={3} maxLength={50} />
          </label>
          <label className="ancho">Nombre completo
            <input value={nuevo.nombre} onChange={(e) => setNuevo({ ...nuevo, nombre: e.target.value })} required maxLength={150} />
          </label>
          <label>Rol
            <select value={nuevo.rol} onChange={(e) => setNuevo({ ...nuevo, rol: e.target.value })}>
              {Object.entries(ROLES).map(([valor, nombre]) => <option key={valor} value={valor}>{nombre}</option>)}
            </select>
          </label>
          <label>Contraseña inicial (mín. 8)
            <input type="password" value={nuevo.password} onChange={(e) => setNuevo({ ...nuevo, password: e.target.value })}
              required minLength={8} autoComplete="new-password" />
          </label>
          <button type="submit" disabled={accion.ocupado}>Crear usuario</button>
        </div>
        <Mensajes accion={accion} />
      </form>

      <div className="panel">
        <h2>Usuarios registrados ({usuarios.length})</h2>
        <div className="tabla-scroll">
          <table className="tabla-productos">
            <thead><tr><th>Usuario</th><th>Nombre</th><th>Rol</th><th>Estado</th><th>Acciones</th></tr></thead>
            <tbody>
              {usuarios.map((u) => {
                const editando = edicion && edicion.id === u.id;
                const cambiandoClave = clave && clave.id === u.id;
                const soyYo = u.usuario.toLowerCase() === (sesion.usuario || "").toLowerCase();
                return (
                  <tr key={u.id} className={u.activo ? "" : "fila-sin-stock"}>
                    <td>{u.usuario}{soyYo && " (tú)"}</td>
                    <td>{editando
                      ? <input value={edicion.nombre} onChange={(e) => setEdicion({ ...edicion, nombre: e.target.value })} />
                      : u.nombre}</td>
                    <td>{editando
                      ? (
                        <select value={edicion.rol} onChange={(e) => setEdicion({ ...edicion, rol: e.target.value })}>
                          {Object.entries(ROLES).map(([valor, nombre]) => <option key={valor} value={valor}>{nombre}</option>)}
                        </select>
                      )
                      : ROLES[u.rol] || u.rol}</td>
                    <td>{u.activo ? "Activo" : "Desactivado"}</td>
                    <td>
                      {cambiandoClave ? (
                        <div className="botones" style={{ margin: 0 }}>
                          <input type="password" placeholder="Nueva contraseña (mín. 8)" value={clave.valor}
                            onChange={(e) => setClave({ ...clave, valor: e.target.value })} autoComplete="new-password" />
                          <button type="button" onClick={guardarClave} disabled={accion.ocupado || clave.valor.length < 8}>Guardar</button>
                          <button type="button" className="boton-secundario-accion" onClick={() => setClave(null)}>Cancelar</button>
                        </div>
                      ) : editando ? (
                        <div className="botones" style={{ margin: 0 }}>
                          <button type="button" onClick={guardarEdicion} disabled={accion.ocupado}>Guardar</button>
                          <button type="button" className="boton-secundario-accion" onClick={() => setEdicion(null)}>Cancelar</button>
                        </div>
                      ) : (
                        <div className="botones" style={{ margin: 0 }}>
                          <button type="button" className="boton-secundario-accion"
                            onClick={() => setEdicion({ id: u.id, nombre: u.nombre, rol: u.rol, activo: u.activo })}>Editar</button>
                          <button type="button" className="boton-secundario-accion"
                            onClick={() => setClave({ id: u.id, usuario: u.usuario, valor: "" })}>Restablecer contraseña</button>
                          {!soyYo && (
                            <button type="button" className={u.activo ? "boton-eliminar" : "boton-secundario-accion"}
                              onClick={() => alternarActivo(u)} disabled={accion.ocupado}>
                              {u.activo ? "Desactivar" : "Reactivar"}
                            </button>
                          )}
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="nota">
          Un usuario desactivado no puede iniciar sesión, pero una sesión ya abierta sigue vigente hasta 8 horas.
          Los usuarios no se eliminan para conservar el historial de sincronizaciones y PDF.
        </p>
      </div>
    </Pagina>
  );
}
