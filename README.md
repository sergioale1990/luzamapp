# LUZAM · Gestión comercial (proyecto unificado)

Une en una sola aplicación web dos proyectos anteriores:

- **Listas de precios** (Java / Spring Boot + React): catálogo por línea, imágenes y PDF.
- **Gestión y Reportes v2.3** (Python, antes de escritorio): reportes de ventas, comparativos
  de gestiones, distribuidores, inventario por producto, Dataset IA y actualizaciones masivas.

Todo corre en contenedores con Docker Compose. Los usuarios solo necesitan un navegador.

## Servicios

| Contenedor | Tecnología | Función |
|---|---|---|
| `nginx` | Nginx | Única puerta de entrada (puerto `PUERTO_WEB`). |
| `frontend` | React + Vite | Interfaz web. |
| `catalogo-service` | Java 17 / Spring Boot | Usuarios, inicio de sesión (JWT), líneas, productos, imágenes. |
| `sync-service` | Java 17 / Spring Boot | Sincroniza precios desde la vista del ERP (solo lectura). |
| `reportes-service` | Java 17 / Spring Boot | PDF de la lista de precios. |
| `analitica-service` | Python 3.12 / FastAPI | Gestión y reportes (los módulos de la app de escritorio). |
| `sqlserver-proyecto` | SQL Server 2022 | Base propia `catalogo_luzam`. |

El ERP (SQL Server 2008 R2) **no** se conteneriza: sigue en su servidor y los contenedores
`sync-service` y `analitica-service` se conectan a él por la red.

## Base del ERP: trabajo y pruebas

Una sola variable del archivo `.env` decide con qué base trabaja todo el sistema:

    ERP_DB_NAME=orixdbs2   # pruebas
    ERP_DB_NAME=orixdbs    # trabajo (oficial)

Después de cambiarla: `docker compose up -d`. La pantalla **Gestión → Inicio** muestra en
todo momento a qué base está conectado el servidor.

La vista `dbo.vw_listas_precios_publicadas` (script en `db/erp/`) debe existir en la base
elegida; hoy está creada en `orixdbs2`, falta crearla en `orixdbs`.

## Puesta en marcha en el servidor

1. Instalar Docker y Docker Compose. El servidor debe alcanzar por red al SQL Server del ERP.
2. Copiar esta carpeta al servidor.
3. `cp .env.example .env` y completar contraseñas, `ERP_DB_HOST`, usuarios del ERP y `JWT_SECRET`.
4. `docker compose up -d --build`
5. Abrir `http://<servidor>/`. Usuario inicial `admin` / `CambiarAhora123!` (cambiarla).

Para actualizar tras un cambio de código: `docker compose up -d --build`.

## Usuarios y roles

| Puede ver | Administrador | Ventas | Gerencia |
|---|:-:|:-:|:-:|
| Listas de precios y PDF | Sí | Sí | Sí |
| Comparativos de gestiones | Sí | Sí | — |
| Reportes de distribuidores | Sí | — | Sí |
| Reportes de ventas, inventario, Dataset IA | Sí | — | — |
| Actualizaciones masivas del ERP | Sí | — | — |
| Panel de catálogo, sincronización y usuarios | Sí | — | — |

- Los usuarios se crean en **Gestión → Usuarios** (solo administradores): alta, cambio de rol,
  desactivar/reactivar y restablecer contraseña. Cada usuario cambia la suya en **Mi contraseña**.
- Las reglas se aplican en los servicios, no solo en el menú: `SecurityConfig` (catalogo y
  reportes) y `analitica-service/src/config.py`. El menú del frontend las refleja desde
  `frontend/src/permisos.js`; si se cambia una regla, cambiarla en ambos lados.
- Un administrador no puede quitarse su propio rol ni desactivarse, y siempre queda al menos
  un administrador activo.
- Un cambio de rol o una desactivación se aplica cuando el usuario vuelve a iniciar sesión
  (la sesión abierta dura como máximo 8 horas).
- La migración `db/init/006_roles.sql` convierte a los antiguos usuarios `VENDEDOR` en `VENTAS`.
  Se aplica sola al ejecutar `docker compose up -d --build`.

## Gestión y reportes (`analitica-service`)

- Los reportes solo ejecutan `SELECT`. Los cálculos son los mismos módulos de la versión de
  escritorio, sin cambios en las fórmulas.
- **Actualizaciones masivas** (precios, descripciones, costos): primero muestran una vista
  previa con valor actual y valor nuevo; se aplican en una sola transacción y quedan en una
  bitácora (usuario, fecha, antes y después). Solo se pueden aplicar si
  `PERMITIR_ESCRITURA_ERP=si`; con `no` (valor por defecto) solo funciona la vista previa.
- Diferencias con la app de escritorio:
  - El tipo de cambio de costos ya no está fijo en el código (9.78): se escribe en pantalla.
  - Si una fila del Excel es inválida o está repetida, no se aplica ningún cambio.
  - La clasificación Nacional/Importada y los períodos de comparativos se guardan en el
    servidor (volumen `analitica_datos`) y son compartidos por todos los usuarios.
  - El Dataset IA corre en segundo plano y se descarga al terminar.

### Tablero de distribuidores

- **Cartera** (Gestión → Cartera distribuidores, solo administradores): asesor, ciudad y sucursal
  de cada distribuidor. Vive en la base propia (`dist_asesores`, `dist_distribuidores`); no se
  escribe en el ERP. La sucursal de un distribuidor es siempre la de su asesor. La carga inicial
  sale de `analitica-service/src/semilla_cartera.json` y solo se aplica con la cartera vacía.
- **Datos**: el tablero no consulta el ERP. Lee un resumen mensual (`dist_ventas_mes`) que el
  servicio reconstruye completo cada noche (`DIST_ACTUALIZACION_HORA`, 02:30 por defecto), al
  arrancar si todavía no hay ninguna carga, y a pedido desde la pantalla de Cartera. Guarda
  `DIST_HISTORIA_ANIOS` años calendario (3 por defecto).
- **Margen**: misma fórmula que Comparativos. Una venta sin costo en el kardex cuenta en ventas
  pero no en margen; el tablero avisa cuando eso supera el 2 % del período.
- **Segmentos** (reglas en `dist_tablero.py`, constante `REGLAS`), sobre meses completos:
  en riesgo = sin compras en 4 meses o caída ≥ 40 % frente a los 12 meses previos;
  consolidado = compra en 8 o más de los últimos 12 meses y supera la mediana;
  por fortalecer = el resto de los que compran; sin compras = nada en 24 meses.
- Gerencia y Administrador ven el tablero; solo Administrador mantiene la cartera.

### Pruebas

    cd analitica-service
    pip install -r requirements.txt httpx
    PYTHONPATH=src python -m unittest discover -s tests

    cd catalogo-service
    mvn test

## Pendiente

- HTTPS en nginx.
- Ejecutar `db/erp/crear_usuarios_erp.sql` en el ERP y poner esos tres usuarios en `.env`
  (`ERP_DB_USER`, `ANALITICA_DB_USER`, `ANALITICA_DB_WRITE_USER`) para dejar de usar `sa`.
- Copia de seguridad de los volúmenes `sqlserver_data`, `imagenes_productos` y `analitica_datos`.
