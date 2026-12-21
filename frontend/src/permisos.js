// Qué puede ver cada rol. Es solo para armar el menú y las rutas: la regla
// real la aplican los servicios (SecurityConfig en Java, config.py en Python).
// Si se cambia aquí, cambiarla también allí.
import { api } from "./api.js";

export const ROLES = {
  ADMIN: "Administrador",
  VENTAS: "Ventas",
  GERENCIA: "Gerencia",
};

const PERMISOS = {
  listas: ["ADMIN", "VENTAS", "GERENCIA"], // listas de precios y su PDF
  comparativos: ["ADMIN", "VENTAS"],
  distribuidores: ["ADMIN", "GERENCIA"],
  gestion: ["ADMIN"], // reportes de ventas, inventario, dataset IA
  actualizaciones: ["ADMIN"],
  cartera: ["ADMIN"], // asignar asesor y ciudad a cada distribuidor
  taller: ["ADMIN", "VENTAS"],
  inventario: ["ADMIN", "GERENCIA"], // tablero de inventario, rotacion y abastecimiento
  admin: ["ADMIN"], // panel de catálogo, sincronización y usuarios
};

export function puede(permiso, rol = api.sesionActual().rol) {
  return (PERMISOS[permiso] || []).includes(rol);
}

export const nombreRol = (rol) => ROLES[rol] || rol;

// Pantallas de gestión, en el orden del menú.
export const PANTALLAS = [
  { ruta: "/gestion/reportes", titulo: "Reportes", permiso: "gestion", texto: "Por línea y detalle de ventas en Excel." },
  { ruta: "/gestion/comparativos", titulo: "Comparativos", permiso: "comparativos", texto: "Ventas y margen por gestión, USD y top 10 por línea." },
  { ruta: "/gestion/tablero-distribuidores", titulo: "Tablero distribuidores", permiso: "distribuidores", texto: "A quién fortalecer, quién está consolidado y a quién se está perdiendo." },
  { ruta: "/gestion/distribuidores", titulo: "Reporte distribuidores", permiso: "distribuidores", texto: "Ventas a clientes con lista 2 y su participación, en Excel." },
  { ruta: "/gestion/cartera", titulo: "Cartera distribuidores", permiso: "cartera", texto: "Asesor, ciudad y sucursal de cada distribuidor." },
  { ruta: "/gestion/taller", titulo: "Taller", permiso: "taller", texto: "Ingresos, margen, técnicos y líneas del taller." },
  { ruta: "/gestion/tablero-inventario", titulo: "Tablero inventario", permiso: "inventario", texto: "Capital inmovilizado, rotación por línea, qué reponer y qué trasladar." },
  { ruta: "/gestion/inventario", titulo: "Inventario por producto", permiso: "gestion", texto: "Stock histórico y ventas de un producto." },
  { ruta: "/gestion/dataset-ia", titulo: "Dataset IA", permiso: "gestion", texto: "Extracción de ventas e inventario para el proyecto de IA." },
  { ruta: "/gestion/actualizaciones", titulo: "Actualizaciones", permiso: "actualizaciones", texto: "Precios, descripciones y costos desde Excel." },
  { ruta: "/gestion/usuarios", titulo: "Usuarios", permiso: "admin", texto: "Altas, roles y contraseñas." },
];

export const pantallasPermitidas = (rol) => PANTALLAS.filter((p) => puede(p.permiso, rol));
