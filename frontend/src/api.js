// Todas las llamadas son relativas: nginx (gateway unico) enruta
// /api/* hacia catalogo-service o reportes-service segun corresponda.

function obtenerToken() {
  return localStorage.getItem("token");
}

// El backend serializa fechas como LocalDateTime en UTC, sin sufijo de
// zona horaria (ej. "2026-07-28T10:15:30"). Sin la "Z", el navegador
// las interpretaria como hora local y se verian corridas. Esta funcion
// se usa en cualquier lugar donde se muestre una fecha que venga del API.
export function parsearFechaUtc(fechaIso) {
  if (!fechaIso) return null;
  const conZona = fechaIso.endsWith("Z") ? fechaIso : `${fechaIso}Z`;
  return new Date(conZona);
}

async function request(path, options = {}) {
  const token = obtenerToken();
  const headers = { ...(options.headers || {}) };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const respuesta = await fetch(path, { ...options, headers });

  // 401 = no autenticado o token vencido (ver AuthenticationEntryPoint
  // en cada microservicio): siempre manda de nuevo al login.
  if (respuesta.status === 401) {
    localStorage.removeItem("token");
    localStorage.removeItem("usuario");
    localStorage.removeItem("nombre");
    localStorage.removeItem("rol");
    window.location.href = "/login";
    throw new Error("Sesión expirada");
  }
  return respuesta;
}

// Envuelve request() y ademas parsea el JSON de forma segura: si la
// respuesta no vino OK, o el cuerpo viene vacio o en texto plano (algunos
// errores del backend devuelven un string, no JSON), esto no debe
// romper la pagina en silencio. Se usa para todo lo que se lista en
// pantalla (lineas, productos, estado de sincronizacion).
async function requestJson(path, options = {}) {
  const respuesta = await request(path, options);
  const texto = await respuesta.text();

  if (!respuesta.ok) {
    throw new Error(texto || `Error ${respuesta.status} al consultar ${path}`);
  }
  if (!texto) return null;

  try {
    return JSON.parse(texto);
  } catch {
    throw new Error(`Respuesta inesperada del servidor en ${path}`);
  }
}

// ---------------------------------------------------------------
// analitica-service (Python): gestion y reportes. Responde los
// errores como JSON {"detail": "..."}; estas funciones lo traducen a
// un Error con ese mensaje para mostrarlo tal cual en pantalla.
// ---------------------------------------------------------------
const BASE_ANALITICA = "/api/analitica";

async function mensajeDeError(respuesta) {
  const texto = await respuesta.text();
  try {
    const cuerpo = JSON.parse(texto);
    if (typeof cuerpo.detail === "string") return cuerpo.detail;
    if (Array.isArray(cuerpo.detail)) return "Revisa los datos enviados (faltan campos o tienen un formato inválido).";
  } catch {
    /* no era JSON */
  }
  if (respuesta.status === 504 || respuesta.status === 502) {
    return "El servidor tardó demasiado o no está disponible. Intenta con un período más corto.";
  }
  return texto || `Error ${respuesta.status}`;
}

function conParametros(ruta, parametros) {
  const query = Object.entries(parametros || {})
    .filter(([, valor]) => valor !== undefined && valor !== null && valor !== "")
    .map(([clave, valor]) => `${clave}=${encodeURIComponent(valor)}`)
    .join("&");
  return `${BASE_ANALITICA}${ruta}${query ? `?${query}` : ""}`;
}

async function pedirAnalitica(ruta, parametros, opciones = {}) {
  const respuesta = await request(conParametros(ruta, parametros), opciones);
  if (!respuesta.ok) throw new Error(await mensajeDeError(respuesta));
  return respuesta;
}

async function descargarAnalitica(ruta, parametros, opciones, nombrePorDefecto) {
  const respuesta = await pedirAnalitica(ruta, parametros, opciones);
  const disposicion = respuesta.headers.get("Content-Disposition") || "";
  const coincidencia = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposicion);
  const nombre = coincidencia ? decodeURIComponent(coincidencia[1]) : nombrePorDefecto;
  const blob = await respuesta.blob();
  const url = window.URL.createObjectURL(blob);
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  enlace.click();
  window.URL.revokeObjectURL(url);
  return nombre;
}

export const analitica = {
  obtener: (ruta, parametros) => pedirAnalitica(ruta, parametros).then((r) => r.json()),
  enviar: (ruta, cuerpo, metodo = "POST") =>
    pedirAnalitica(ruta, null, { method: metodo, body: JSON.stringify(cuerpo) }).then((r) => r.json()),
  enviarArchivo: (ruta, archivo, campos = {}) => {
    const formulario = new FormData();
    formulario.append("archivo", archivo);
    Object.entries(campos).forEach(([clave, valor]) => formulario.append(clave, valor));
    return pedirAnalitica(ruta, null, { method: "POST", body: formulario }).then((r) => r.json());
  },
  descargar: (ruta, parametros, nombre = "reporte.xlsx") => descargarAnalitica(ruta, parametros, {}, nombre),
  descargarConCuerpo: (ruta, cuerpo, nombre = "reporte.xlsx") =>
    descargarAnalitica(ruta, null, { method: "POST", body: JSON.stringify(cuerpo) }, nombre),
};

export const api = {
  login: (usuario, password) =>
    fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ usuario, password }),
    }),

  obtenerLineas: () => requestJson("/api/lineas"),

  // publicado: undefined/null = todos, true = solo agregados al catalogo,
  // false = solo los que aun no se agregaron.
  obtenerProductosAdmin: (lineaId, q, publicado) =>
    requestJson(
      `/api/admin/productos?lineaId=${lineaId}${q ? `&q=${encodeURIComponent(q)}` : ""}${
        publicado === true || publicado === false ? `&publicado=${publicado}` : ""
      }`
    ),

  publicarLote: (codigos, publicado) =>
    request("/api/admin/productos/publicar-lote", {
      method: "PUT",
      body: JSON.stringify({ codigos, publicado }),
    }),

  eliminarProducto: (codigo) =>
    request(`/api/admin/productos/${codigo}`, { method: "DELETE" }),

  obtenerProductos: (lineaId, q) =>
    requestJson(`/api/productos?lineaId=${lineaId}${q ? `&q=${encodeURIComponent(q)}` : ""}`),

  togglePublicado: (codigo, publicado) =>
    request(`/api/productos/${codigo}/publicar?publicado=${publicado}`, { method: "PUT" }),

  subirImagen: (codigo, archivo) => {
    const formData = new FormData();
    formData.append("archivo", archivo);
    return request(`/api/productos/${codigo}/imagen`, { method: "POST", body: formData });
  },

  dispararSincronizacion: () => request("/api/sincronizacion", { method: "POST" }),

  estadoSincronizacion: () => requestJson("/api/sincronizacion/estado"),

  descargarPdf: (lineaId, lineaNombre) =>
    request(`/api/reportes/pdf?lineaId=${lineaId}&lineaNombre=${encodeURIComponent(lineaNombre)}`),

  // El orden de grupos/subgrupos es especifico de cada linea (cada linea
  // puede tener un "fuerte" distinto), por eso todas estas llamadas
  // reciben lineaId.
  obtenerOrdenGrupos: (lineaId) => requestJson(`/api/orden/grupos?lineaId=${lineaId}`),

  obtenerOrdenSubgrupos: (lineaId, grupo) =>
    requestJson(`/api/orden/subgrupos?lineaId=${lineaId}&grupo=${encodeURIComponent(grupo)}`),

  guardarOrdenGrupos: (lineaId, nombres) =>
    request("/api/admin/orden/grupos", {
      method: "PUT",
      body: JSON.stringify({ lineaId, nombres }),
    }),

  guardarOrdenSubgrupos: (lineaId, grupo, nombres) =>
    request("/api/admin/orden/subgrupos", {
      method: "PUT",
      body: JSON.stringify({ lineaId, grupo, nombres }),
    }),

  // --- Usuarios (solo ADMIN) y cuenta propia ---
  listarUsuarios: () => requestJson("/api/admin/usuarios"),
  crearUsuario: (datos) => requestJson("/api/admin/usuarios", { method: "POST", body: JSON.stringify(datos) }),
  actualizarUsuario: (id, datos) =>
    requestJson(`/api/admin/usuarios/${id}`, { method: "PUT", body: JSON.stringify(datos) }),
  restablecerPassword: (id, nueva) =>
    requestJson(`/api/admin/usuarios/${id}/password`, { method: "PUT", body: JSON.stringify({ nueva }) }),
  cambiarMiPassword: (actual, nueva) =>
    requestJson("/api/cuenta/password", { method: "PUT", body: JSON.stringify({ actual, nueva }) }),

  guardarSesion: (token, nombre, rol, usuario) => {
    localStorage.setItem("token", token);
    localStorage.setItem("usuario", usuario || "");
    localStorage.setItem("nombre", nombre);
    localStorage.setItem("rol", rol);
  },

  cerrarSesion: () => {
    localStorage.removeItem("token");
    localStorage.removeItem("usuario");
    localStorage.removeItem("nombre");
    localStorage.removeItem("rol");
  },

  sesionActual: () => ({
    token: localStorage.getItem("token"),
    usuario: localStorage.getItem("usuario"),
    nombre: localStorage.getItem("nombre"),
    rol: localStorage.getItem("rol"),
  }),
};
