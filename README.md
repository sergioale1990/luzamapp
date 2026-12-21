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

### Devoluciones

Las ventas que reporta el sistema son **netas de devoluciones**. Alcanza al comparativo de
gestiones, al tablero de distribuidores y al reporte Excel de distribuidores.

- Fuente: las notas de crédito del ERP (`vtdevpro` / `vtdetdev`, tipo `10101`, estado vigente).
  Cada nota apunta a la venta que anula, y de esa venta se toman el cliente, el asesor y el
  almacén, porque la nota no los guarda.
- Solo se consideran notas cuya venta de origen **sigue vigente** y pertenece a los mismos puntos
  de venta (09003, 09004, 09007) y almacenes que suma el reporte: así la devolución resta
  exactamente de lo que se sumó, y quedan fuera las notas de puntos de venta antiguos.
- **Restan en el período de la nota**, no en el de la venta que anula. Es el criterio contable:
  una venta de diciembre devuelta en enero resta en enero, y una gestión ya cerrada no cambia de
  cifra al llegar una devolución tardía.
- El costo devuelto viene en la propia nota, así que el margen devuelto es exacto y no se consulta
  el kardex. Si a una nota le faltara el costo se resta la venta y no el margen, la misma regla
  que para una venta sin costo.
- No hay columnas aparte: las cifras ya son netas. El importe restado se informa como nota al pie
  en pantalla y en la hoja `Parámetros` del Excel, y en la hoja `Detalle de cálculo` cada
  devolución aparece como `Movimiento = Devolución` con importes negativos.
- Una línea, un mes o un distribuidor pueden quedar en **negativo** si se devolvió más de lo que se
  vendió en el período, y así se muestra. Donde el total no es positivo, la participación y la
  variación se informan como n.a. en lugar de un porcentaje con el signo invertido.
- El taller queda fuera: ninguna nota de crédito apunta a una factura de taller (186xx).
- Requiere permisos de lectura sobre `vtdevpro` y `vtdetdev`: están en
  `db/erp/crear_usuarios_erp.sql`, que hay que volver a ejecutar tras actualizar.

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
- **Devoluciones**: netas, en el mes de la nota (ver *Devoluciones*). El denominador de la
  participación también va neto, para que numerador y denominador midan lo mismo.
- **Segmentos** (reglas en `dist_tablero.py`, constante `REGLAS`), sobre meses completos:
  en riesgo = sin compras en 4 meses o caída ≥ 40 % frente a los 12 meses previos;
  consolidado = compra en 8 o más de los últimos 12 meses y supera la mediana;
  por fortalecer = el resto de los que compran; sin compras = nada en 24 meses.
- **Nombres de vendedores**: el código de vendedor de cada venta (`vtvpcven`) es un código de persona;
  su nombre se copia de `epersona` en cada actualización y se guarda en `dist_vendedores`. Si esa
  consulta falla (por permisos, por ejemplo) la actualización igual termina y la ficha muestra el
  código; el aviso queda en el mensaje de la carga.
- Gerencia y Administrador ven el tablero; solo Administrador mantiene la cartera.

### Comparativo de gestiones

Un renglón cuyo costo no se puede determinar en el kardex **no detiene el reporte**: su venta se
cuenta y su margen no, igual que en el tablero de distribuidores y en el reporte de taller. El
importe sin costo se muestra en pantalla, en la hoja `Parámetros` del Excel y, caso por caso, en
la hoja `Observaciones`. Mientras existan esos renglones el margen de esa gestión está
subestimado. Lo único que sí detiene el reporte es un renglón sin importe de venta.

Un producto sin línea en el ERP se agrupa como "Sin catálogo" en lugar de detener el reporte.

Las ventas y el margen son netos de devoluciones (ver *Devoluciones*); la columna en pantalla dice
"Ventas netas Bs" y el importe restado de cada gestión aparece al pie de la tabla de totales.

### Tablero de inventario, rotación y abastecimiento

**Gestión → Tablero inventario** (roles ADMIN y GERENCIA; se cambia con
`ANALITICA_ROLES_INVENTARIO`). Consulta el ERP en vivo: el inventario es de este instante.

- **Almacenes**. Venden y cuentan para todo: Depósito Central (05494), Sucre (05405),
  La Paz (05406) y Taller Repuestos (05498). El Showroom (05495) es exhibición: suma al capital
  inmovilizado pero no a la rotación, porque desde ahí hay que traspasar para vender. Quedan fuera
  Central Tarija (05401, en desuso), Alquiler Astra (05493) y Taller-Astra (05408). Impormaq
  Santa Cruz (05414) es consignación y tiene su propio reporte.
- **Movimiento**: salidas del kardex con transacción 05605. Es la única fuente que recoge por igual
  la venta normal y la del taller, así que Taller Repuestos no necesita trato aparte.
- **Días de inventario por línea** = costo del stock en almacenes que venden ÷ costo de venta
  diario del período. Una línea sin ventas no tiene días que calcular: se informa, no se inventa.
- **Días sin vender**: desde la última salida por venta en el kardex. No se usa
  `ivalmpro.ivapfuve` porque trae fechas de relleno (555 filas anteriores al año 2000 y 803 iguales
  a la fecha de alta) que se leerían como "hace 9.000 días" en vez de "nunca se vendió".
- **Punto de reposición**: el stock mínimo del ERP está cargado en 54 filas de 55.701, así que no
  se usa. Se calcula como demanda diaria del período × cobertura exigida, y la cobertura es el
  intervalo real entre reposiciones de la línea por un factor ajustable en pantalla. El plazo de
  reposición **no se puede medir**: no hay fecha de pedido en ninguna parte del ERP.
- **Origen de la línea**: por dónde entra su mercadería. Documento 04301 (INGRESO) es importación
  y 04601 (INGRESO COMPRA LOCAL) es nacional; una línea con menos del 80 % por una vía es mixta.
  Las diferencias de conteo tienen transacción propia (05504 y 05601) y quedan excluidas por
  código, sin umbrales de importe. Si una línea no tuvo reposiciones suficientes para medir su
  intervalo se usa el valor por omisión de su origen, que es un supuesto declarado.
- **Quiebre**: producto que se vendió en el período y hoy está en cero. Entra en la reposición con
  disponible cero, que es justamente donde más falta hace.
- **Traslado sugerido**: excedente sobre la propia cobertura de un almacén frente al faltante de
  otro. Todo el stock del showroom cuenta como excedente.
- **Costo de reposición**: el costo en bolivianos de cada producto quedó fijado al tipo de cambio
  del día en que entró, así que con la devaluación el inventario viejo figura mucho más barato de
  lo que costaría reponerlo. El tablero informa las dos cifras, como la valorización paralela de un
  ERP grande: el costo histórico, que cuadra con la contabilidad y no se toca, y el costo de
  reposición (costo en dólares del ERP por el tipo de cambio vigente). La diferencia es **resultado
  por tenencia**: ganancia real pero por una sola vez, que se agota al reponer el stock; no es
  margen comercial y no sirve para fijar precios. El tipo de cambio sale de `cobtcamb` y se puede
  fijar otro en pantalla, por ejemplo el paralelo que usa el comparativo de gestiones.
- **Consignación**: `/inventario/consignacion` valoriza el almacén de Impormaq al costo y al
  precio de lista (2 por defecto), con el tipo de cambio del día. La diferencia es el margen que
  está en poder del distribuidor.
- **Exactitud del inventario**: diferencias de conteo físico por mes y almacén. Faltantes y
  sobrantes van separados: netearlos esconde dos errores en una cifra chica. El reporte incluye
  los ajustes más grandes, porque un solo asiento de regularización puede ser casi todo el total
  y no es mercadería perdida.
- Requiere permisos de lectura sobre `ivtraspa`, `ivdtrasp`, `ivcomloc`, `ivdcoloc`, `ivrecpro`,
  `ivdrepro`, `ivconteo`, `ivdcoteo`, `coprovee`, `coordcom`, `ivgrupro` y `ivsubpro`: están en
  `db/erp/crear_usuarios_erp.sql` y, sueltos, en `db/erp/permisos_inventario.sql`.

### Reporte de taller

- **Gestión → Taller** (roles ADMIN y VENTAS; se cambia con `ANALITICA_ROLES_TALLER`). Dos pestañas:
  - *Reporte del período*: período, sucursal y línea opcional. En pantalla y en Excel, con el
    detalle renglón por renglón, por técnico, por línea y por cliente.
  - *Comparativo entre períodos*: dos períodos cualesquiera, comparados por línea de repuesto,
    clase de trabajo y técnico, con la variación de ingreso y de margen. Una línea que no existía
    en el período anterior se muestra como +100 %, misma convención que el comparativo de gestiones.
- Fuente: las facturas de servicio del taller (`vsevtase` / `vsdvtase`, tipos 186xx, una por
  sucursal) en estado vigente; las anuladas quedan fuera. Incluye las facturas sin orden de trabajo.
- **Todo en bolivianos**: el taller factura en Bs y el costo del repuesto queda guardado en Bs en
  la propia factura, así que no interviene ningún tipo de cambio.
- Ingreso = venta neta del renglón (con el descuento ya aplicado) menos su IVA. El margen de la
  mano de obra es ese ingreso (los servicios no tienen costo); el de los repuestos resta el costo
  del renglón. No se resta el impuesto a las transacciones, igual que en Comparativos.
- Mano de obra y repuestos se distinguen por la clase del renglón (`vsclaser`). El técnico sale
  del renglón de servicio realizado; los repuestos no tienen técnico.
- Requiere permisos de lectura sobre las tablas `vs*` y `cobparam`: están en
  `db/erp/crear_usuarios_erp.sql`, que hay que volver a ejecutar tras actualizar.

### Pruebas

    cd analitica-service
    pip install -r requirements.txt httpx
    PYTHONPATH=src python -m unittest discover -s tests

    cd catalogo-service
    mvn test

## Pendiente

- HTTPS en nginx.
- `product_report.py` y `reports.py` (listados históricos de producto y de línea) siguen mostrando
  las ventas en bruto: ahí cada renglón es un documento concreto, no un total.
- Ejecutar `db/erp/crear_usuarios_erp.sql` en el ERP y poner esos tres usuarios en `.env`
  (`ERP_DB_USER`, `ANALITICA_DB_USER`, `ANALITICA_DB_WRITE_USER`) para dejar de usar `sa`.
- Copia de seguridad de los volúmenes `sqlserver_data`, `imagenes_productos` y `analitica_datos`.
