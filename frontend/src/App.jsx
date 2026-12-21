import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import Login from "./pages/Login.jsx";
import Lineas from "./pages/Lineas.jsx";
import Productos from "./pages/Productos.jsx";
import Admin from "./pages/Admin.jsx";
import Cuenta from "./pages/Cuenta.jsx";
import Gestion from "./pages/gestion/Gestion.jsx";
import Reportes from "./pages/gestion/Reportes.jsx";
import Inventario from "./pages/gestion/Inventario.jsx";
import TableroInventario from "./pages/gestion/TableroInventario.jsx";
import Comparativos from "./pages/gestion/Comparativos.jsx";
import Distribuidores from "./pages/gestion/Distribuidores.jsx";
import DatasetIA from "./pages/gestion/DatasetIA.jsx";
import Actualizaciones from "./pages/gestion/Actualizaciones.jsx";
import Usuarios from "./pages/gestion/Usuarios.jsx";
import TableroDistribuidores from "./pages/gestion/TableroDistribuidores.jsx";
import Cartera from "./pages/gestion/Cartera.jsx";
import Taller from "./pages/gestion/Taller.jsx";
import { api } from "./api.js";
import { puede } from "./permisos.js";

// Cada ruta declara el permiso que exige (ver permisos.js). Sin permiso
// se vuelve a las listas de precios, que los tres roles pueden ver.
function RutaPrivada({ children, permiso }) {
  const { token, rol } = api.sesionActual();
  if (!token) return <Navigate to="/login" replace />;
  if (permiso && !puede(permiso, rol)) return <Navigate to="/lineas" replace />;
  return children;
}

const RUTAS = [
  ["/lineas", Lineas, "listas"],
  ["/lineas/:lineaId/productos", Productos, "listas"],
  ["/admin", Admin, "admin"],
  ["/cuenta", Cuenta, null],
  ["/gestion", Gestion, null],
  ["/gestion/reportes", Reportes, "gestion"],
  ["/gestion/inventario", Inventario, "gestion"],
  ["/gestion/tablero-inventario", TableroInventario, "inventario"],
  ["/gestion/dataset-ia", DatasetIA, "gestion"],
  ["/gestion/comparativos", Comparativos, "comparativos"],
  ["/gestion/distribuidores", Distribuidores, "distribuidores"],
  ["/gestion/tablero-distribuidores", TableroDistribuidores, "distribuidores"],
  ["/gestion/cartera", Cartera, "cartera"],
  ["/gestion/taller", Taller, "taller"],
  ["/gestion/actualizaciones", Actualizaciones, "actualizaciones"],
  ["/gestion/usuarios", Usuarios, "admin"],
];

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      {RUTAS.map(([ruta, Pagina, permiso]) => (
        <Route
          key={ruta}
          path={ruta}
          element={
            <RutaPrivada permiso={permiso}>
              <Pagina />
            </RutaPrivada>
          }
        />
      ))}
      <Route path="*" element={<Navigate to="/lineas" replace />} />
    </Routes>
  );
}
